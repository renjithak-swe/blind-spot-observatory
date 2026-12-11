"""M08-S2: bounded image intake (ADR A11) and authorised delivery."""

from __future__ import annotations

import io
from uuid import uuid4

import pytest
from bso.modules.contributions import media
from PIL import Image

from tests.auth_helpers import dev_token


def _jpeg(size=(64, 48), exif=True) -> bytes:
    im = Image.new("RGB", size, (30, 120, 80))
    out = io.BytesIO()
    kw = {}
    if exif:
        e = Image.Exif()
        e[0x010F] = "SecretCameraMaker"
        e[0x0112] = 6  # orientation: rotate 270
        kw["exif"] = e
    im.save(out, "JPEG", **kw)
    return out.getvalue()


def _png(size=(32, 32), mode="RGBA") -> bytes:
    out = io.BytesIO()
    Image.new(mode, size, (10, 20, 30, 128) if mode == "RGBA" else (10, 20, 30)).save(out, "PNG")
    return out.getvalue()


def test_exif_is_removed_and_orientation_applied():
    src = _jpeg()
    assert b"SecretCameraMaker" in src
    s = media.sanitize(src)
    assert s.media_type == "image/jpeg" and b"SecretCameraMaker" not in s.data and len(Image.open(io.BytesIO(s.data)).getexif()) == 0
    assert (s.width, s.height) == (48, 64)  # rotated by the EXIF orientation before the metadata was dropped


def test_png_keeps_type_and_trailing_payload_is_dropped():
    s = media.sanitize(_png() + b"PK\x03\x04hidden-archive")
    assert s.media_type == "image/png" and b"PK\x03\x04" not in s.data and b"hidden-archive" not in s.data


@pytest.mark.parametrize("payload", [
    b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
    b"<html><script>alert(1)</script></html>",
    b"GIF89a\x01\x00\x01\x00\x00\x00\x00;",
    b"PK\x03\x04" + b"0" * 100,
    b"\xff\xd8\xff\xe0 truncated jpeg",
    b"",
])
def test_non_images_and_malformed_files_are_refused(payload):
    with pytest.raises(media.MediaRejected):
        media.sanitize(payload)


def test_decompression_bomb_and_oversize_are_refused():
    with pytest.raises(media.MediaRejected):
        media.sanitize(_png((5000, 5000), "RGB"))        # 25 MP > 20 MP
    with pytest.raises(media.MediaRejected):
        media.sanitize(b"\xff\xd8\xff" + b"0" * (media.MAX_UPLOAD_BYTES + 1))


def test_large_image_is_bounded_to_4096():
    s = media.sanitize(_png((4500, 3000), "RGB"))  # 13.5 MP, allowed; edge reduced
    assert max(s.width, s.height) <= 4096


@pytest.mark.integration
class TestAssetEndpoints:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        from fastapi.testclient import TestClient
        with TestClient(app) as c:
            self.c, self.tag = c, uuid4().hex[:6]
            c.headers["Authorization"] = f"Bearer {dev_token(c, f'mo-{self.tag}')}"
            inv = c.post("/api/v1/investigations", json={"slug": f"m08m-{self.tag}", "title": "m", "questions": ["q?"]}).json()["investigation_id"]
            self.cid = c.post("/api/v1/contribution-drafts", json={"investigation_id": inv, "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED", "content": {"account": "x"}}).json()["contribution_id"]
            yield

    def _up(self, data, alt="a green lake", name="x.jpg", ctype="image/jpeg"):
        return self.c.post(f"/api/v1/contributions/{self.cid}/assets", files={"file": (name, data, ctype)}, data={"alt_text": alt})

    def test_upload_list_deliver_with_private_headers_and_remove(self):
        r = self._up(_jpeg())
        assert r.status_code == 201 and "original file was not kept" in r.json()["note"]
        aid = r.json()["asset_id"]
        assert [a["alt_text"] for a in self.c.get(f"/api/v1/contributions/{self.cid}/assets").json()] == ["a green lake"]
        got = self.c.get(f"/api/v1/contribution-assets/{aid}/content")
        assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
        assert got.headers["cache-control"] == "private, no-store" and got.headers["x-content-type-options"] == "nosniff"
        assert "sandbox" in got.headers["content-security-policy"] and b"SecretCameraMaker" not in got.content
        other = dev_token(self.c, f"stranger-{self.tag}")
        assert self.c.get(f"/api/v1/contribution-assets/{aid}/content", headers={"Authorization": f"Bearer {other}"}).status_code == 404
        assert self.c.get(f"/api/v1/contribution-assets/{aid}/content", headers={"Authorization": ""}).status_code == 401
        assert self.c.delete(f"/api/v1/contribution-assets/{aid}").status_code == 204
        assert self.c.get(f"/api/v1/contribution-assets/{aid}/content").status_code == 404

    def test_claimed_type_and_extension_are_ignored_and_bad_input_is_422(self):
        assert self._up(b"<svg onload=alert(1)>", name="cat.jpg", ctype="image/jpeg").status_code == 422
        assert self._up(_jpeg(), name="cat.svg", ctype="image/svg+xml").status_code == 201  # judged by content, stored as the real type
        assert self._up(_jpeg(), alt="   ").status_code == 422

    def test_limit_and_discard_takes_images_with_it(self):
        for _ in range(media.MAX_ASSETS_PER_DRAFT):
            assert self._up(_png()).status_code == 201
        assert self._up(_png()).status_code == 422
        assert self.c.delete(f"/api/v1/contributions/{self.cid}/draft").status_code == 204
        assert self.c.get(f"/api/v1/contributions/{self.cid}/assets").status_code == 404

    def test_no_new_images_after_submit(self):
        self.c.post(f"/api/v1/contributions/{self.cid}/consent", json={"permitted_purposes": ["REVIEW"], "permitted_audiences": ["STEWARDS"], "attribution_policy": "ANONYMOUS", "spatial_precision_policy": "NONE"})
        assert self.c.post(f"/api/v1/contributions/{self.cid}/submit").status_code == 200
        assert self._up(_jpeg()).status_code == 409

"""M02-S4 controlled raster delivery: tiles only through the API, for visible experiments, from
the products bucket, with fixed render parameters and no shared caching."""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from bso.config import settings
from bso.modules.processing import router as processing
from sqlalchemy import text

from tests.auth_helpers import db
from tests.test_m01_access import _login
from tests.test_m02_admission import (
    SMALL_FOOTPRINT,
    _experiment,
    _investigation_with_version,
    client,
)

PNG = b"\x89PNG\r\n\x1a\nfake"


@pytest.fixture
def tiler(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, str]]]:
    calls: list[tuple[str, dict[str, str]]] = []

    async def fake(url: str, params: dict[str, str]) -> httpx.Response:
        calls.append((url, params))
        return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})

    monkeypatch.setattr(processing, "fetch_tile", fake)
    monkeypatch.setattr(settings, "tiler_url", "http://tiler:80")
    return calls


async def _published(api: Any, uri: str = "s3://bso-products/ndvi/run-1.tif", op: str | None = "sentinel2_ndvi") -> str:
    """An experiment whose job succeeded and published a manifest with output `uri`."""
    inv, ver = await _investigation_with_version(api, SMALL_FOOTPRINT)
    exp = (await api.post("/api/v1/processing-experiments", _experiment(inv, ver))).json()["experiment_id"]
    r = await api.c.post(f"/api/v1/processing-experiments/{exp}/jobs", headers={**api.h, "Idempotency-Key": "t1"})
    assert r.status_code == 202, r.text
    async with db() as s:
        job = (await s.execute(text("UPDATE bso.processing_job SET status = 'SUCCEEDED' "
                                    "WHERE experiment_id = CAST(:e AS uuid) RETURNING id"), {"e": exp})).scalar_one()
        att = (await s.execute(text("""INSERT INTO bso.processing_attempt
                                           (processing_job_id, attempt_number, state, worker_id, lease_generation,
                                            lease_expires_at, heartbeat_at, started_at, finished_at)
                                       VALUES (:j, 1, 'SUCCEEDED', 'test', 1, now(), now(), now(), now())
                                       RETURNING id"""), {"j": job})).scalar_one()
        await s.execute(text("""INSERT INTO bso.processing_manifest (processing_job_id, processing_attempt_id,
                                    manifest_uri, manifest_content, manifest_checksum, schema_version,
                                    technical_validation, scientific_validation)
                                VALUES (:j, :a, :u, CAST(:c AS jsonb), 'x', '1', '{}', '{}')"""),
                        {"j": job, "a": att, "u": f"s3://bso-products/manifests/{uuid4()}.json",
                         "c": json.dumps({"output": {"s3_uri": uri}, **({"operation": {"name": op}} if op else {})})})
    return str(exp)


async def test_owner_gets_a_private_tile_rendered_from_the_stored_object(tiler: list) -> None:
    async with client() as c:
        a = await _login(c, f"tile-{uuid4().hex[:6]}")
        exp = await _published(a)
        r = await a.c.get(f"/api/v1/processing-experiments/{exp}/tiles/3/5/2.png", headers=a.h)
        assert r.status_code == 200 and r.content == PNG
        assert r.headers["content-type"] == "image/png"
        assert r.headers["cache-control"] == "private, no-store"
        assert tiler == [("http://tiler:80/cog/tiles/WebMercatorQuad/3/5/2.png",
                          {"url": "s3://bso-products/ndvi/run-1.tif", "rescale": "-1,1", "colormap_name": "rdylgn"})]


async def test_hidden_experiment_tiles_look_missing(tiler: list) -> None:
    async with client() as c:
        a = await _login(c, f"tile-{uuid4().hex[:6]}")
        outsider = await _login(c, f"out-{uuid4().hex[:6]}")
        exp = await _published(a)
        url = f"/api/v1/processing-experiments/{exp}/tiles/0/0/0.png"
        for who in (outsider.h, {}):  # another user, and no token at all
            r = await c.get(url, headers=who)
            assert (r.status_code, r.json()["detail"]) == (404, "Not Found")
        assert tiler == []


@pytest.mark.parametrize("uri", [
    "s3://other-bucket/x.tif",
    "https://evil.example/x.tif",
    "/vsicurl/https://evil.example/x.tif",
    "s3://bso-products/../secrets/x.tif",
    "s3://bso-products/x.tif?y=1",
    "s3://bso-products/x.vrt",
])
async def test_only_products_bucket_objects_are_rendered(tiler: list, uri: str) -> None:
    async with client() as c:
        a = await _login(c, f"tile-{uuid4().hex[:6]}")
        exp = await _published(a, uri)
        r = await a.c.get(f"/api/v1/processing-experiments/{exp}/tiles/0/0/0.png", headers=a.h)
        assert r.status_code == 502
        assert tiler == []


async def test_tile_coordinates_and_tiler_answers(tiler: list, monkeypatch: pytest.MonkeyPatch) -> None:
    async with client() as c:
        a = await _login(c, f"tile-{uuid4().hex[:6]}")
        exp = await _published(a)
        base = f"/api/v1/processing-experiments/{exp}/tiles"
        for zxy in ("2/4/0", "2/0/4", "23/0/0", "-1/0/0"):
            assert (await a.c.get(f"{base}/{zxy}.png", headers=a.h)).status_code == 422, zxy
        assert tiler == []

        async def answer(status: int, ctype: str) -> Any:
            async def fake(url: str, params: dict[str, str]) -> httpx.Response:
                return httpx.Response(status, content=b"x", headers={"content-type": ctype})
            return fake
        monkeypatch.setattr(processing, "fetch_tile", await answer(404, "application/json"))
        r = await a.c.get(f"{base}/1/0/0.png", headers=a.h)
        assert r.status_code == 204 and r.headers["cache-control"] == "private, no-store"
        monkeypatch.setattr(processing, "fetch_tile", await answer(200, "text/html"))  # never relayed
        assert (await a.c.get(f"{base}/1/0/0.png", headers=a.h)).status_code == 502
        monkeypatch.setattr(settings, "tiler_url", "")
        assert (await a.c.get(f"{base}/1/0/0.png", headers=a.h)).status_code == 503


async def test_tile_errors_are_not_cacheable_and_busy_tiler_sheds_load(tiler: list, monkeypatch: pytest.MonkeyPatch) -> None:
    async with client() as c:
        a = await _login(c, f"tile-{uuid4().hex[:6]}")
        exp = await _published(a)
        r = await c.get(f"/api/v1/processing-experiments/{exp}/tiles/0/0/0.png")  # hidden from guests
        assert r.status_code == 404 and r.headers["cache-control"] == "private, no-store"
        monkeypatch.setattr(processing, "_tiles_inflight", settings.max_tiler_concurrency)
        r = await a.c.get(f"/api/v1/processing-experiments/{exp}/tiles/0/0/0.png", headers=a.h)
        assert (r.status_code, r.headers["retry-after"]) == (503, "1")
        assert tiler == []


async def test_cancel_job() -> None:
    from sqlalchemy import text as sql
    async with client() as c:
        a = await _login(c, f"cancel-{uuid4().hex[:6]}")
        outsider = await _login(c, f"out-{uuid4().hex[:6]}")
        inv, ver = await _investigation_with_version(a, SMALL_FOOTPRINT)
        exp = (await a.post("/api/v1/processing-experiments", _experiment(inv, ver))).json()["experiment_id"]
        jobs = []
        for key in ("c1", "c2"):
            r = await a.c.post(f"/api/v1/processing-experiments/{exp}/jobs", headers={**a.h, "Idempotency-Key": key})
            jobs.append(r.json()["job_id"])
        assert (await outsider.post(f"/api/v1/processing-jobs/{jobs[0]}/cancel", {})).status_code == 404
        r = await a.post(f"/api/v1/processing-jobs/{jobs[0]}/cancel", {})
        assert (r.status_code, r.json()["status"]) == (200, "CANCELLED")
        assert (await a.post(f"/api/v1/processing-jobs/{jobs[0]}/cancel", {})).status_code == 409
        async with db() as s:
            await s.execute(sql("UPDATE bso.processing_job SET status = 'RUNNING' WHERE id = CAST(:j AS uuid)"),
                            {"j": jobs[1]})
        r = await a.post(f"/api/v1/processing-jobs/{jobs[1]}/cancel", {})
        assert r.json()["status"] == "CANCEL_REQUESTED"


async def test_render_parameters_follow_the_operation_never_the_request(tiler: list) -> None:
    """M04-S4: NDVI gets its fixed range and colormap; a source preview is drawn as the provider's
    8-bit RGB with nothing of ours; an operation without a render rule is never drawn."""
    async with client() as c:
        a = await _login(c, f"tile-{uuid4().hex[:6]}")
        for op, expected in (("sentinel2_ndvi", {"rescale": "-1,1", "colormap_name": "rdylgn"}), ("source_preview", {})):
            exp = await _published(a, op=op)
            tiler.clear()
            r = await a.c.get(f"/api/v1/processing-experiments/{exp}/tiles/1/0/0.png?rescale=0,1&colormap_name=x", headers=a.h)
            assert r.status_code == 200
            assert tiler[0][1] == {"url": "s3://bso-products/ndvi/run-1.tif", **expected}
        for op in ("unknown_op", None):
            exp = await _published(a, op=op)
            tiler.clear()
            assert (await a.c.get(f"/api/v1/processing-experiments/{exp}/tiles/1/0/0.png", headers=a.h)).status_code == 502
            assert tiler == []


async def test_point_inspection_reports_missing_as_none_not_zero(tiler: list, monkeypatch: pytest.MonkeyPatch) -> None:
    async with client() as c:
        a = await _login(c, f"pt-{uuid4().hex[:6]}")
        exp = await _published(a)
        url = f"/api/v1/processing-experiments/{exp}/point/77.66/12.93"
        assert (await c.get(url)).status_code == 404  # hidden from guests

        def answer(status: int, body: str) -> Any:
            async def fake(u: str, params: dict[str, str]) -> httpx.Response:
                return httpx.Response(status, text=body)
            return fake
        monkeypatch.setattr(processing, "fetch_tile", answer(200, '{"values":[0.41]}'))
        assert (await a.c.get(url, headers=a.h)).json() == {"lon": 77.66, "lat": 12.93, "inside_raster": True, "value": 0.41}
        monkeypatch.setattr(processing, "fetch_tile", answer(200, '{"values":[NaN]}'))
        assert (await a.c.get(url, headers=a.h)).json()["value"] is None
        monkeypatch.setattr(processing, "fetch_tile", answer(500, '{"detail":"Point is outside dataset bounds"}'))
        assert (await a.c.get(url, headers=a.h)).json()["inside_raster"] is False
        monkeypatch.setattr(processing, "fetch_tile", answer(500, "boom"))
        assert (await a.c.get(url, headers=a.h)).status_code == 502
        assert (await a.c.get(url.replace("12.93", "95"), headers=a.h)).status_code == 422

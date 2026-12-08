"""M03-S2 guest -> signed-in handoff (T31): explicit, one-time, 15 minutes, bound to the sign-in
attempt it started, no geometry in URLs, wrong account never restores, shared device cleared,
multi-tab compare-and-set. Runs against the dev seam and the fake OIDC provider."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from bso import admission
from bso.config import settings
from bso.main import app
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from tests.auth_helpers import db
from tests.test_m01_oidc import APP, Issuer, _csrf, _error, _start, _sub, issuer  # noqa: F401

pytestmark = pytest.mark.integration

W, S, E, N = 77.601, 12.901, 77.609, 12.909
CLOCKWISE = {"type": "Polygon", "coordinates": [[[W, S], [W, N], [E, N], [E, S], [W, S]]]}
DRAFT = {"geometry": CLOCKWISE, "label": "Bellandur Lake", "region": "Bengaluru"}


@pytest.fixture(autouse=True)
def _app(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "public_base_url", APP)
    admission.reset()


def browser() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url=APP)


async def _dev(c: AsyncClient, name: str | None = None, *, handoff_area: bool = False) -> None:
    data: dict[str, Any] = {"username": name or f"h-{uuid4().hex[:8]}"}
    if handoff_area:
        data["handoff_area"] = "true"
    assert (await c.post("/api/v1/auth/dev-session", data=data)).status_code == 200


async def _claim(c: AsyncClient, revision: int) -> Any:
    return await c.post("/api/v1/handoff/claim", json={"revision": revision},
                        headers={"X-CSRF-Token": await _csrf(c)})


async def test_dev_seam_round_trip_is_explicit_and_one_time() -> None:
    async with browser() as c:
        r = await c.post("/api/v1/handoff", json=DRAFT)
        assert r.status_code == 200 and r.json() == {"revision": 1}
        cookie = r.headers["set-cookie"]
        assert "HttpOnly" in cookie and "Max-Age=900" in cookie and "77.6" not in cookie
        assert (await c.get("/api/v1/handoff")).json()["status"] == "PENDING"
        await _dev(c, handoff_area=True)
        draft = (await c.get("/api/v1/handoff")).json()
        assert draft["status"] == "BOUND"  # waiting for an explicit choice: nothing was created
        r = await _claim(c, 1)
        assert r.status_code == 200, r.text
        ring = r.json()["geometry"]["coordinates"][0]
        assert ring[1] == [E, S]  # canonical (counter-clockwise), not the clockwise input
        assert (await _claim(c, 1)).status_code == 404  # one-time
        assert (await c.get("/api/v1/handoff")).status_code == 404


@pytest.mark.parametrize("headers", [{"Origin": "https://evil.test"}, {"Sec-Fetch-Site": "cross-site"}])
async def test_cross_site_writes_are_refused(headers: dict[str, str]) -> None:
    async with browser() as c:
        assert (await c.post("/api/v1/handoff", json=DRAFT, headers=headers)).status_code == 403
        assert (await c.post("/api/v1/handoff", json=DRAFT, headers={"Origin": APP})).status_code == 200
        assert (await c.request("DELETE", "/api/v1/handoff", headers=headers)).status_code == 403
        assert (await c.get("/api/v1/handoff")).status_code == 200


async def test_competing_tabs_need_the_current_revision() -> None:
    async with browser() as c:
        await c.post("/api/v1/handoff", json=DRAFT)
        r = await c.post("/api/v1/handoff", json={**DRAFT, "label": "Tab A", "revision": 1})
        assert r.json() == {"revision": 2}
        stale = await c.post("/api/v1/handoff", json={**DRAFT, "label": "Tab B", "revision": 1})
        assert stale.status_code == 409 and stale.json()["detail"]["current"]["label"] == "Tab A"
        await _dev(c, handoff_area=True)
        assert (await _claim(c, 1)).status_code == 409  # the user must see the newer version first
        assert (await _claim(c, 2)).json()["label"] == "Tab A"


async def test_expired_drafts_are_gone() -> None:
    async with browser() as c:
        await c.post("/api/v1/handoff", json=DRAFT)
        async with db() as s:
            await s.execute(text("UPDATE bso.handoff_draft SET expires_at = now() - interval '1 second' "
                                 "WHERE status = 'PENDING' AND label = 'Bellandur Lake' AND created_at > now() - interval '1 minute'"))
        assert (await c.get("/api/v1/handoff")).status_code == 404
        await _dev(c, handoff_area=True)
        assert (await _claim(c, 1)).status_code == 404


async def test_another_persons_ordinary_sign_in_discards_the_draft() -> None:
    """Guest A starts the handoff and walks away; B signs in normally on the same browser."""
    async with browser() as c:
        await c.post("/api/v1/handoff", json=DRAFT)
        await _dev(c, "person-b")  # not started from the handoff
        assert (await c.get("/api/v1/handoff")).status_code == 404
        assert (await _claim(c, 1)).status_code == 404


async def test_wrong_account_and_sign_out_never_restore() -> None:
    async with browser() as c:
        await c.post("/api/v1/handoff", json=DRAFT)
        await _dev(c, f"a-{uuid4().hex[:6]}", handoff_area=True)
        await _dev(c, f"b-{uuid4().hex[:6]}")  # a different account signs in on this browser
        assert (await c.get("/api/v1/handoff")).status_code == 404
        assert (await _claim(c, 1)).status_code == 404
    async with browser() as c:
        await c.post("/api/v1/handoff", json=DRAFT)
        await _dev(c, handoff_area=True)
        r = await c.post("/api/v1/auth/logout", headers={"X-CSRF-Token": await _csrf(c)})
        assert r.status_code == 200 and "bso_handoff=" in r.headers.get("set-cookie", "")
        assert (await c.get("/api/v1/handoff")).status_code == 404  # shared device: cleared


async def test_signed_in_users_and_bad_geometry_are_refused() -> None:
    async with browser() as c:
        bad = {**DRAFT, "geometry": {"type": "Point", "coordinates": [W, S]}}
        assert (await c.post("/api/v1/handoff", json=bad)).status_code == 422
        await _dev(c)
        assert (await c.post("/api/v1/handoff", json=DRAFT)).status_code == 403  # a session needs CSRF
        r = await c.post("/api/v1/handoff", json=DRAFT, headers={"X-CSRF-Token": await _csrf(c)})
        assert r.status_code == 409  # signed-in users have nothing to hand off


async def test_oidc_handoff_binds_to_its_own_sign_in(issuer: Issuer) -> None:  # noqa: F811
    async with browser() as c:
        await c.post("/api/v1/handoff", json=DRAFT)
        r = await c.get("/api/v1/auth/login", params={"handoff_area": "true", "return_to": "/elsewhere"})
        state = dict(p.split("=", 1) for p in urlsplit(r.headers["location"]).query.split("&"))["state"]
        issuer.authorize = {"state": state, "nonce": dict(p.split("=", 1) for p in
                                                           urlsplit(r.headers["location"]).query.split("&"))["nonce"]}
        issuer.claims = {"sub": _sub()}
        r = await c.get("/api/v1/auth/callback", params={"code": "c", "state": state})
        assert r.status_code == 303 and r.headers["location"] == "/handoff"  # fixed path, no id or geometry
        assert (await c.get("/api/v1/handoff")).json()["status"] == "BOUND"
        assert (await _claim(c, 1)).status_code == 200


async def test_oidc_cancel_keeps_the_draft_and_returns_to_the_choice(issuer: Issuer) -> None:  # noqa: F811
    async with browser() as c:
        await c.post("/api/v1/handoff", json=DRAFT)
        r = await c.get("/api/v1/auth/login", params={"handoff_area": "true"})
        state = dict(p.split("=", 1) for p in urlsplit(r.headers["location"]).query.split("&"))["state"]
        r = await c.get("/api/v1/auth/callback", params={"state": state, "error": "access_denied"})
        assert r.headers["location"] == "/handoff?auth_error=login_cancelled"
        assert (await c.get("/api/v1/handoff")).json()["status"] == "PENDING"


async def test_an_ordinary_oidc_sign_in_after_an_abandoned_handoff_discards_it(issuer: Issuer) -> None:  # noqa: F811
    async with browser() as c:
        await c.post("/api/v1/handoff", json=DRAFT)
        await c.get("/api/v1/auth/login", params={"handoff_area": "true"})  # abandoned at the provider
        state = await _start(c, issuer)  # someone else starts an ordinary sign-in
        assert (await c.get("/api/v1/handoff")).status_code == 404
        issuer.claims = {"sub": _sub()}
        await c.get("/api/v1/auth/callback", params={"code": "c", "state": state})
        assert (await c.get("/api/v1/handoff")).status_code == 404
        assert _error(await c.get("/api/v1/auth/callback", params={"code": "c", "state": state})) is not None

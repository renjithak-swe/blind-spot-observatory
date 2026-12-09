"""M03-S1 place search broker (A04): explicit submit, whitelist, shared cache, global pacing,
no identity upstream, no direct geocoder from the browser."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest
from bso import admission
from bso.config import settings
from bso.main import app
from bso.modules.places import router as places
from httpx import ASGITransport, AsyncClient

NOMINATIM_ROW = {
    "place_id": 1, "licence": "Data © OpenStreetMap contributors, ODbL 1.0", "osm_type": "relation",
    "osm_id": 7902476, "lat": "12.9352", "lon": "77.6774", "display_name": "Bellandur Lake, Bengaluru",
    "boundingbox": ["12.9200", "12.9500", "77.6500", "77.6900"], "importance": 0.5, "extratags": {"x": "y"},
}


def client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.fixture
def upstream(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    seen: list[httpx.Request] = []
    body: list[Any] = [[NOMINATIM_ROW, {"osm_type": "node"}]]  # second row malformed: dropped

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=body[0])

    monkeypatch.setattr(places, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(places, "_check_url", lambda url: None)
    monkeypatch.setattr(settings, "geocoder_min_interval_seconds", 0.0)
    places.reset()
    admission.reset()
    return seen


async def test_returns_only_whitelisted_fields_with_attribution(upstream: list[httpx.Request]) -> None:
    async with client() as c:
        r = await c.post("/api/v1/places/search", json={"q": "Bellandur  Lake"})
    assert r.status_code == 200
    data = r.json()
    assert data["attribution"] == "© OpenStreetMap contributors"
    assert data["results"] == [{"display_name": "Bellandur Lake, Bengaluru", "lat": "12.9352", "lon": "77.6774",
                                "boundingbox": ["12.92", "12.95", "77.65", "77.69"], "osm_type": "relation",
                                "osm_id": 7902476}]
    (req,) = upstream
    assert req.url.params["q"] == "Bellandur Lake"  # whitespace normalised
    assert "BlindSpotObservatory" in req.headers["user-agent"]
    assert "@" not in req.headers["user-agent"]
    for h in ("authorization", "cookie", "x-forwarded-for"):
        assert h not in req.headers


async def test_query_is_never_in_the_url_and_short_queries_are_refused(upstream: list[httpx.Request]) -> None:
    async with client() as c:
        assert (await c.get("/api/v1/places/search", params={"q": "Bellandur"})).status_code == 405
        assert (await c.post("/api/v1/places/search", json={"q": "  a "})).status_code == 422
        assert (await c.post("/api/v1/places/search", json={"q": "x" * 201})).status_code == 422
        assert (await c.post("/api/v1/places/search", json={"q": "ab\x00c"})).status_code == 422
    assert upstream == []


async def test_shared_cache_answers_repeat_queries_without_upstream(upstream: list[httpx.Request]) -> None:
    async with client() as c:
        a = await c.post("/api/v1/places/search", json={"q": "Bellandur Lake"})
        b = await c.post("/api/v1/places/search", json={"q": "bellandur lake"})
    assert (a.json()["cached"], b.json()["cached"]) == (False, True)
    assert len(upstream) == 1


async def test_upstream_calls_are_spaced_across_all_clients(upstream: list[httpx.Request],
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "geocoder_min_interval_seconds", 0.2)
    stamps: list[float] = []
    orig = places._client

    def stamped() -> httpx.AsyncClient:
        stamps.append(asyncio.get_running_loop().time())
        return orig()

    monkeypatch.setattr(places, "_client", stamped)
    async with client() as c:
        await asyncio.gather(*(c.post("/api/v1/places/search", json={"q": f"place {i}"}) for i in range(3)))
    assert len(upstream) == 3
    gaps = [b - a for a, b in zip(stamps, stamps[1:], strict=False)]
    assert all(g >= 0.19 for g in gaps), gaps


async def test_full_queue_answers_503_without_calling_upstream(upstream: list[httpx.Request],
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(places, "_waiting", settings.geocoder_max_queue)
    async with client() as c:
        r = await c.post("/api/v1/places/search", json={"q": "Bellandur Lake"})
    assert r.status_code == 503 and "Retry-After" in r.headers
    assert upstream == []


@pytest.mark.parametrize("answer", [httpx.Response(500), httpx.Response(302, headers={"location": "http://10.0.0.1/"}),
                                    httpx.Response(200, content=b"not json"), httpx.Response(200, json={"a": 1})])
async def test_upstream_failure_is_a_502_and_not_cached(answer: httpx.Response,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return answer

    monkeypatch.setattr(places, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(places, "_check_url", lambda url: None)
    monkeypatch.setattr(settings, "geocoder_min_interval_seconds", 0.0)
    places.reset()
    admission.reset()
    async with client() as c:
        for _ in range(2):
            r = await c.post("/api/v1/places/search", json={"q": "Bellandur Lake"})
            assert r.status_code == 502
            assert "10.0.0.1" not in r.text
    assert len(calls) == 2  # failures are not cached


async def test_ssrf_check_runs_on_the_configured_geocoder(monkeypatch: pytest.MonkeyPatch) -> None:
    places.reset()
    admission.reset()
    monkeypatch.setattr(settings, "geocoder_url", "https://169.254.169.254/search")
    monkeypatch.setattr(places, "_client", lambda: pytest.fail("no request may be sent"))
    async with client() as c:
        r = await c.post("/api/v1/places/search", json={"q": "Bellandur Lake"})
    assert r.status_code == 502


async def test_per_client_rate_limit(upstream: list[httpx.Request], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "places_per_minute", 2)
    async with client() as c:
        codes = [(await c.post("/api/v1/places/search", json={"q": f"place {i}"})).status_code for i in range(3)]
    assert codes == [200, 200, 429]


def test_no_query_text_in_logs(caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    async def run() -> None:
        def boom(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("down")
        monkeypatch.setattr(places, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(boom)))
        monkeypatch.setattr(places, "_check_url", lambda url: None)
        places.reset()
        admission.reset()
        async with client() as c:
            await c.post("/api/v1/places/search", json={"q": "my private farm plot"})
    asyncio.run(run())
    assert "private farm" not in caplog.text
    assert json.dumps("private farm") not in caplog.text


def _answer_only_for(monkeypatch: pytest.MonkeyPatch, known: str, seen: list[str]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        q = request.url.params["q"]
        seen.append(q)
        return httpx.Response(200, json=[NOMINATIM_ROW] if q == known else [])

    monkeypatch.setattr(places, "_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(places, "_check_url", lambda url: None)
    monkeypatch.setattr(settings, "geocoder_min_interval_seconds", 0.0)
    places.reset()
    admission.reset()


async def test_unknown_landmark_falls_back_to_the_trailing_locality(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    _answer_only_for(monkeypatch, "belathur", seen)
    async with client() as c:
        r = await c.post("/api/v1/places/search", json={"q": "whitestone landmark belathur"})
    data = r.json()
    assert r.status_code == 200 and len(data["results"]) == 1
    assert data["matched_query"] == "belathur"  # the UI says this is not an exact match
    assert seen == ["whitestone landmark belathur", "landmark belathur", "belathur"]


async def test_no_match_anywhere_is_an_empty_answer_with_bounded_upstream_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    _answer_only_for(monkeypatch, "nothing-matches", seen)
    async with client() as c:
        r = await c.post("/api/v1/places/search", json={"q": "one two three four"})
    assert r.json()["results"] == [] and r.json()["matched_query"] is None
    assert len(seen) == 1 + places.MAX_FALLBACKS


async def test_exact_match_does_not_fall_back(upstream: list[httpx.Request]) -> None:
    async with client() as c:
        r = await c.post("/api/v1/places/search", json={"q": "Bellandur Lake"})
    assert r.json()["matched_query"] is None and len(upstream) == 1

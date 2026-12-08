"""M02-S3 admission: bounded input is rejected before any provider, database or queue work."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from bso import admission
from bso.config import settings
from bso.main import app
from bso.modules.catalogue import stac_adapter
from httpx import ASGITransport, AsyncClient

SQUARE = {"type": "Polygon", "coordinates": [[[77.6, 12.9], [77.7, 12.9], [77.7, 13.0], [77.6, 13.0], [77.6, 12.9]]]}
SEARCH = {"provider": "earth_search", "collection": "sentinel2_l2a_collection1", "aoi": SQUARE,
          "datetime": {"start": "2024-01-01T00:00:00Z", "end": "2024-02-01T00:00:00Z"}}


def client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.fixture
def provider_calls(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Count provider calls; each call fails fast as a provider error (502)."""
    calls: list[Any] = []

    async def fake(self: Any, *args: Any) -> Any:
        calls.append(args)
        raise stac_adapter.ProviderError("fake provider")
    monkeypatch.setattr(stac_adapter.StacCatalogueProvider, "search", fake)
    monkeypatch.setattr(stac_adapter.StacCatalogueProvider, "inspect", fake)
    return calls


@pytest.fixture
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr(admission, "clock", lambda: now[0])
    return now


# --- geometry ----------------------------------------------------------------------------------

@pytest.mark.parametrize("aoi, why", [
    ({"type": "Point", "coordinates": [float("nan"), 0]}, "NaN"),
    ({"type": "Point", "coordinates": [float("inf"), 0]}, "Infinity"),
    ({"type": "Point", "coordinates": [True, 0]}, "boolean"),
    ({"type": "Point", "coordinates": [181, 0]}, "longitude range"),
    ({"type": "Point", "coordinates": [0, -91]}, "latitude range"),
    ({"type": "Point", "coordinates": [0, 0], "crs": {"type": "name"}}, "crs member"),
    ({"type": "GeometryCollection", "geometries": []}, "unsupported type"),
    ({"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]}, "self-intersecting"),
    ({"type": "Polygon", "coordinates": [[[0, 0], [5, 0], [5, 5], [0, 5], [0, 0]]]}, "area (~300,000 km²)"),
    ({"type": "Polygon", "coordinates": "nope"}, "not arrays"),
    ({"type": "Polygon", "coordinates": [[[[0, 0]]]]}, "wrong depth"),
])
def test_inadmissible_aoi(aoi: dict, why: str) -> None:
    with pytest.raises(ValueError):
        admission.validate_aoi(aoi)


def test_vertex_limit_is_checked_before_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    import shapely.geometry
    monkeypatch.setattr(shapely.geometry, "shape", lambda *_: pytest.fail("shapely reached"))
    ring = [[0.0, 0.0]] * (settings.max_aoi_vertices + 1)
    with pytest.raises(ValueError, match="vertices"):
        admission.validate_aoi({"type": "LineString", "coordinates": ring})


def test_admissible_aoi_and_polygonal_rule() -> None:
    assert admission.validate_aoi(SQUARE) is SQUARE  # ~120 km², geodesic
    with pytest.raises(ValueError):
        admission.validate_aoi({"type": "Point", "coordinates": [77.6, 12.9]}, polygonal=True)


# --- dates -------------------------------------------------------------------------------------

def test_dates() -> None:
    admission.validate_dates("2024-01-01", "2024-02-01T00:00:00Z")  # naive read as UTC: no TypeError
    for start, end in (("2024-02-01", "2024-01-01"), ("1990-01-01", "2024-01-01"), ("2999-01-01", "2999-02-01"),
                       ("yesterday", "2024-01-01")):
        with pytest.raises(ValueError):
            admission.validate_dates(start, end)


# --- endpoints: reject before upstream ---------------------------------------------------------

@pytest.mark.parametrize("change", [
    {"aoi": {"type": "Point", "coordinates": [float("nan"), 0]}},
    {"aoi": {"type": "Polygon", "coordinates": [[[0, 0], [5, 0], [5, 5], [0, 5], [0, 0]]]}},
    {"datetime": {"start": "2024-01-01", "end": "2024-02-01T00:00:00Z"}, "maxItems": 501},
    {"datetime": {"start": "1990-01-01", "end": "2024-01-01"}},
])
async def test_discovery_rejects_before_provider(provider_calls: list[Any], change: dict) -> None:
    async with client() as c:
        # Raw text: a client can send NaN/Infinity literals, which Python's json parser accepts.
        r = await c.post("/api/v1/discovery/search", content=json.dumps({**SEARCH, **change}),
                         headers={"content-type": "application/json"})
    assert r.status_code == 422, r.text
    assert provider_calls == []


async def test_mixed_naive_and_aware_dates_are_not_a_500(provider_calls: list[Any]) -> None:
    async with client() as c:
        r = await c.post("/api/v1/discovery/search",
                         json={**SEARCH, "datetime": {"start": "2024-01-01", "end": "2024-02-01T00:00:00Z"}})
    assert r.status_code == 502 and len(provider_calls) == 1  # admitted; the fake provider fails


async def test_body_cap_counts_bytes_not_headers() -> None:
    big = b"{" + b" " * (settings.max_body_bytes + 10) + b"}"

    async def chunks():  # no Content-Length: chunked transfer
        for i in range(0, len(big), 65536):
            yield big[i:i + 65536]
    async with client() as c:
        assert (await c.post("/api/v1/discovery/search", content=big,
                             headers={"content-type": "application/json"})).status_code == 413
        assert (await c.post("/api/v1/discovery/search", content=chunks(),
                             headers={"content-type": "application/json"})).status_code == 413
        r = await c.post("/api/v1/discovery/search", content=big,
                         headers={"content-type": "application/json", "content-length": "12"})
        assert r.status_code in (400, 413, 422) and r.status_code != 200  # a lying header never admits
        assert (await c.post("/api/v1/discovery/search", content=b"{}",
                             headers={"content-type": "application/json", "content-length": "x1"})).status_code == 413


# --- rate limits -------------------------------------------------------------------------------

async def test_discovery_rate_limit_with_retry_after(provider_calls: list[Any], frozen_clock: list[float]) -> None:
    async with client() as c:
        for _ in range(settings.discovery_per_minute):
            assert (await c.post("/api/v1/discovery/search", json=SEARCH)).status_code == 502
        r = await c.post("/api/v1/discovery/search", json=SEARCH)
        assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
        calls = len(provider_calls)
        frozen_clock[0] += 60.0 / settings.discovery_per_minute  # one token back
        assert (await c.post("/api/v1/discovery/search", json=SEARCH)).status_code == 502
        assert (await c.post("/api/v1/discovery/search", json=SEARCH)).status_code == 429
    assert len(provider_calls) == calls + 1


async def test_forwarding_headers_do_not_change_the_client(frozen_clock: list[float]) -> None:
    async with client() as c:
        codes = [(await c.post("/api/v1/auth/token", data={"username": f"xff{i}"},
                               headers={"X-Forwarded-For": f"10.0.0.{i}", "Forwarded": f"for=10.0.1.{i}"})).status_code
                 for i in range(settings.dev_login_per_minute + 1)]
    assert codes[:-1] == [200] * settings.dev_login_per_minute and codes[-1] == 429


def test_client_key_ignores_headers() -> None:
    from starlette.requests import Request
    req = Request({"type": "http", "headers": [(b"x-forwarded-for", b"1.2.3.4")], "client": ("9.9.9.9", 1)})
    assert admission.client_key(req, None) == "peer:9.9.9.9"
    assert admission.client_key(req, "a1") == "actor:a1"


async def test_bucket_memory_is_bounded(frozen_clock: list[float]) -> None:
    for i in range(admission._MAX_KEYS + 50):
        admission._take(f"k{i}", admission.Limit(1, 1))
    assert len(admission._buckets) <= admission._MAX_KEYS


# --- upstream concurrency ----------------------------------------------------------------------

async def test_saturated_provider_path_sheds_load_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = asyncio.Event()

    async def blocked(self: Any, *args: Any) -> Any:
        await gate.wait()
        raise stac_adapter.ProviderError("released")
    monkeypatch.setattr(stac_adapter.StacCatalogueProvider, "search", blocked)
    async with client() as c:
        held = [asyncio.create_task(c.post("/api/v1/discovery/search", json=SEARCH))
                for _ in range(settings.max_upstream_concurrency)]
        # Wait (bounded) until every held request owns a slot; a fixed number of loop turns was flaky.
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 5
        while admission._inflight < settings.max_upstream_concurrency and loop.time() < deadline:
            await asyncio.sleep(0.01)
        assert admission._inflight == settings.max_upstream_concurrency
        r = await asyncio.wait_for(c.post("/api/v1/discovery/search", json=SEARCH), timeout=5)
        assert r.status_code == 503 and r.headers["Retry-After"]
        gate.set()
        assert [x.status_code for x in await asyncio.gather(*held)] == [502] * settings.max_upstream_concurrency
    assert admission._inflight == 0  # slots released on error

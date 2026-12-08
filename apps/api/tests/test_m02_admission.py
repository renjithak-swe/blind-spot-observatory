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
    assert admission.validate_aoi(SQUARE) == SQUARE  # ~120 km², geodesic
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


# --- processing admission (database) -----------------------------------------------------------

async def _investigation_with_version(api: Any, footprint_wkt: str | None) -> tuple[str, str]:
    from uuid import uuid4

    from sqlalchemy import text

    from tests.auth_helpers import db
    r = await api.post("/api/v1/investigations", {"slug": f"adm-{uuid4().hex[:10]}", "title": "adm"})
    inv = r.json()["investigation_id"]
    async with db() as s:
        ev = (await s.execute(text("""INSERT INTO bso.evidence (title, evidence_kind, epistemic_class)
            VALUES ('adm', 'SOURCE_OBSERVATION', 'EMPIRICAL') RETURNING id"""))).scalar_one()
        acq = (await s.execute(text("""INSERT INTO bso.acquisition (footprint)
            VALUES (ST_Multi(ST_GeomFromText(CAST(:w AS text), 4326))) RETURNING id"""), {"w": footprint_wkt})).scalar_one()
        ver = (await s.execute(text("""INSERT INTO bso.evidence_version (evidence_id, version_number, acquisition_id)
            VALUES (:e, 1, :a) RETURNING id"""), {"e": ev, "a": acq})).scalar_one()
        await s.execute(text("INSERT INTO bso.investigation_evidence (investigation_id, evidence_id) VALUES (CAST(:i AS uuid), :e)"),
                        {"i": inv, "e": ev})
        await s.execute(text("INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id) VALUES (CAST(:i AS uuid), :v)"),
                        {"i": inv, "v": ver})
    r = await api.post(f"/api/v1/investigations/{inv}/aoi", {"name": "analysis", "geojson": SMALL_AOI})
    assert r.status_code == 201, r.text
    AOI_OF[inv] = r.json()["aoi_id"]
    return inv, str(ver)


# M03-S1: NDVI needs an analysis area; helper investigations get a small one (inside SMALL_FOOTPRINT).
SMALL_AOI = {"type": "Polygon", "coordinates": [[[77.601, 12.901], [77.609, 12.901], [77.609, 12.909],
                                                 [77.601, 12.909], [77.601, 12.901]]]}  # ~0.8 km²
AOI_OF: dict[str, str] = {}


def _experiment(inv: str, ver: str) -> dict[str, Any]:
    return {"investigation_id": inv, "name": "ndvi", "operation_name": "sentinel2_ndvi", "operation_version": "1.0.0",
            "inputs": [{"evidence_version_id": ver, "input_role": "source"}], "aoi_version_id": AOI_OF[inv]}


SMALL_FOOTPRINT = "POLYGON((77.6 12.9, 77.61 12.9, 77.61 12.91, 77.6 12.91, 77.6 12.9))"  # ~1.2 km²


async def _experiment_count(inv: str) -> int:
    from sqlalchemy import text

    from tests.auth_helpers import db
    async with db() as s:
        return (await s.execute(text("SELECT count(*) FROM bso.processing_experiment WHERE investigation_id = CAST(:i AS uuid)"),
                                {"i": inv})).scalar_one()


async def test_pixel_budget_unknown_footprint_is_a_full_scene(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.test_m01_access import _login
    monkeypatch.setattr(settings, "max_job_pixels", 100_000_000.0)  # below one full scene (121 M)
    monkeypatch.setattr(settings, "analysis_max_km2", {})  # the infrastructure limit alone, no method limit
    async with client() as c:
        a = await _login(c, f"px-{id(c)}")
        inv, ver = await _investigation_with_version(a, None)
        r = await a.post("/api/v1/processing-experiments", {**_experiment(inv, ver), "aoi_version_id": None})
        assert r.status_code == 422 and "pixel" in r.json()["detail"], r.text
        assert await _experiment_count(inv) == 0  # rejected before any insert
        inv2, ver2 = await _investigation_with_version(a, SMALL_FOOTPRINT)
        assert (await a.post("/api/v1/processing-experiments", _experiment(inv2, ver2))).status_code == 201


async def test_job_quota_per_actor_and_total(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.test_m01_access import _login
    monkeypatch.setattr(settings, "max_active_jobs_per_actor", 2)
    monkeypatch.setattr(settings, "max_active_jobs_total", 10**6)  # independent of other tests' jobs
    async with client() as c:
        a = await _login(c, f"q-{id(c)}")
        inv, ver = await _investigation_with_version(a, SMALL_FOOTPRINT)
        exp = (await a.post("/api/v1/processing-experiments", _experiment(inv, ver))).json()["experiment_id"]
        url = f"/api/v1/processing-experiments/{exp}/jobs"
        codes = [(await a.c.post(url, headers={**a.h, "Idempotency-Key": f"k{i}"})).status_code for i in range(3)]
        assert codes == [202, 202, 429]
        # a replay of an admitted key is not new work: still answered
        assert (await a.c.post(url, headers={**a.h, "Idempotency-Key": "k0"})).json()["was_existing"] is True
        monkeypatch.setattr(settings, "max_active_jobs_per_actor", 100)
        monkeypatch.setattr(settings, "max_active_jobs_total", 0)
        r = await a.c.post(url, headers={**a.h, "Idempotency-Key": "k9"})
        assert r.status_code == 503 and r.headers["Retry-After"]


async def test_idempotency_key_is_scoped_to_the_experiment() -> None:
    """Two users choosing the same key never collide, and neither learns about the other."""
    from tests.test_m01_access import _login
    async with client() as c:
        a, b = await _login(c, f"ia-{id(c)}"), await _login(c, f"ib-{id(c)}")
        jobs = []
        for api in (a, b):
            inv, ver = await _investigation_with_version(api, SMALL_FOOTPRINT)
            exp = (await api.post("/api/v1/processing-experiments", _experiment(inv, ver))).json()["experiment_id"]
            r = await api.c.post(f"/api/v1/processing-experiments/{exp}/jobs", headers={**api.h, "Idempotency-Key": "shared"})
            assert r.status_code == 202 and r.json()["was_existing"] is False, r.text
            jobs.append(r.json()["job_id"])
        assert jobs[0] != jobs[1]


async def test_lists_are_paged_with_stable_order() -> None:
    from tests.test_m01_access import _login
    async with client() as c:
        a = await _login(c, f"pg-{id(c)}")
        inv = (await a.post("/api/v1/investigations", {"slug": f"pg-{id(c)}", "title": "paging"})).json()["investigation_id"]
        made = {(await a.post(f"/api/v1/investigations/{inv}/claims", {"statement": f"c{i}", "epistemic_class": "INFERRED"})).json()["claim_id"]
                for i in range(5)}
        url = f"/api/v1/investigations/{inv}/claims"
        pages = [[x["id"] for x in (await a.get(f"{url}?limit=2&offset={o}")).json()] for o in (0, 2, 4)]
        assert [len(p) for p in pages] == [2, 2, 1]
        assert set(sum(pages, [])) == made and len(sum(pages, [])) == 5  # disjoint and complete
        for bad in ("limit=0", "limit=501", "offset=-1", "offset=100001"):
            assert (await a.get(f"{url}?{bad}")).status_code == 422, bad


# --- S3 review fixes ---------------------------------------------------------------------------

def test_opposite_windings_cannot_cancel_area() -> None:
    ccw = [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]
    cw = [[[20, 0], [20, 10], [30, 10], [30, 0], [20, 0]]]
    with pytest.raises(ValueError, match="area"):
        admission.validate_aoi({"type": "MultiPolygon", "coordinates": [ccw, cw]}, polygonal=True)


def test_every_ordinate_must_be_finite() -> None:
    with pytest.raises(ValueError, match="finite"):
        admission.validate_aoi({"type": "Point", "coordinates": [1, 1, float("inf")]})


def test_ipv6_peers_share_a_bucket_per_64() -> None:
    from starlette.requests import Request
    key = lambda host: admission.client_key(Request({"type": "http", "headers": [], "client": (host, 1)}), None)  # noqa: E731
    assert key("2001:db8:1:2::1") == key("2001:db8:1:2:ffff::9") != key("2001:db8:1:3::1")
    assert key("192.0.2.1") == "peer:192.0.2.1"


async def test_provider_deadline_answers_but_keeps_the_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    """A provider that never answers: the caller gets 504 at the deadline, and the slot stays held
    until the thread really ends (threads cannot be killed)."""
    import threading
    release = threading.Event()
    monkeypatch.setattr(settings, "provider_deadline_seconds", 0.2)
    adapter = stac_adapter.StacCatalogueProvider.__new__(stac_adapter.StacCatalogueProvider)
    with pytest.raises(stac_adapter.ProviderTimeoutError):
        await adapter._call(lambda: release.wait(10))
    assert admission._inflight == 1
    release.set()
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 5
    while admission._inflight and loop.time() < deadline:
        await asyncio.sleep(0.01)
    assert admission._inflight == 0


@pytest.mark.parametrize("change", [
    {"operation_name": "rm_rf", "operation_version": "1.0.0"},
    {"operation_version": "9.9.9"},
    {"parameters": {"cloud_mask_policy": "anything"}},
    {"parameters": {"shell": "x"}},
])
async def test_unknown_operations_and_parameters_are_refused(change: dict) -> None:
    from tests.test_m01_access import _login
    async with client() as c:
        a = await _login(c, f"op-{id(c)}")
        inv, ver = await _investigation_with_version(a, SMALL_FOOTPRINT)
        r = await a.post("/api/v1/processing-experiments", {**_experiment(inv, ver), **change})
        assert r.status_code == 422, r.text
        assert await _experiment_count(inv) == 0


async def test_jobs_outside_the_quota_window_do_not_count(monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy import text

    from tests.auth_helpers import db
    from tests.test_m01_access import _login
    monkeypatch.setattr(settings, "max_active_jobs_per_actor", 1)
    monkeypatch.setattr(settings, "max_active_jobs_total", 10**6)
    async with client() as c:
        a = await _login(c, f"win-{id(c)}")
        inv, ver = await _investigation_with_version(a, SMALL_FOOTPRINT)
        exp = (await a.post("/api/v1/processing-experiments", _experiment(inv, ver))).json()["experiment_id"]
        url = f"/api/v1/processing-experiments/{exp}/jobs"
        assert (await a.c.post(url, headers={**a.h, "Idempotency-Key": "w1"})).status_code == 202
        assert (await a.c.post(url, headers={**a.h, "Idempotency-Key": "w2"})).status_code == 429
        async with db() as s:  # the first job was queued two days ago and never ran
            await s.execute(text("UPDATE bso.processing_job SET created_at = now() - interval '2 days' "
                                 "WHERE experiment_id = CAST(:e AS uuid)"), {"e": exp})
        assert (await a.c.post(url, headers={**a.h, "Idempotency-Key": "w2"})).status_code == 202

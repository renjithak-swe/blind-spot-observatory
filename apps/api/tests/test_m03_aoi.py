"""M03-S1: one canonical AOI from any entry method; discovery vs analysis limits (T01)."""

from __future__ import annotations

from typing import Any

import pytest
from bso import admission
from bso.config import settings
from bso.main import app
from httpx import ASGITransport, AsyncClient

W, S, E, N = 77.601, 12.901, 77.609, 12.909
# The same square as a map drag (clockwise, repeated vertex) and as typed bbox corners.
DRAWN = {"type": "Polygon", "coordinates": [[[W, S], [W, N], [W, N], [E, N], [E, S], [W, S]]]}
TYPED = {"type": "Polygon", "coordinates": [[[W, S], [E, S], [E, N], [W, N], [W, S]]]}
# ~741 km²: a city-scale bbox (about 0.25° x 0.25° at 13° N).
CITY = {"type": "Polygon", "coordinates": [[[77.45, 12.85], [77.70, 12.85], [77.70, 13.10], [77.45, 13.10], [77.45, 12.85]]]}


def client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _ring_is_ccw(ring: list[list[float]]) -> bool:
    return sum((b[0] - a[0]) * (b[1] + a[1]) for a, b in zip(ring, ring[1:], strict=False)) < 0


def test_map_drawing_and_typed_bbox_give_the_same_canonical_geometry() -> None:
    drawn, typed = admission.aoi_facts(DRAWN), admission.aoi_facts(TYPED)
    ring = drawn.canonical["coordinates"][0]
    assert _ring_is_ccw(ring)  # RFC 7946 exterior
    assert all(a != b for a, b in zip(ring, ring[1:], strict=False))  # no repeated positions
    assert sorted(map(tuple, ring[:-1])) == sorted(map(tuple, typed.canonical["coordinates"][0][:-1]))
    assert drawn.area_km2 == pytest.approx(typed.area_km2)
    assert drawn.bbox == pytest.approx((W, S, E, N))


def test_holes_are_clockwise_and_multipolygon_parts_oriented() -> None:
    hole = [[77.603, 12.903], [77.605, 12.903], [77.605, 12.905], [77.603, 12.905], [77.603, 12.903]]  # ccw
    facts = admission.aoi_facts({"type": "Polygon", "coordinates": [TYPED["coordinates"][0], hole]})
    exterior, inner = facts.canonical["coordinates"]
    assert _ring_is_ccw(exterior) and not _ring_is_ccw(inner)
    multi = admission.aoi_facts({"type": "MultiPolygon", "coordinates": [DRAWN["coordinates"]]})
    assert _ring_is_ccw(multi.canonical["coordinates"][0][0])


async def test_validate_route_reports_discovery_and_per_method_analysis_eligibility() -> None:
    admission.reset()
    async with client() as c:
        small = (await c.post("/api/v1/aoi/validate", json={"geometry": DRAWN})).json()
        city = (await c.post("/api/v1/aoi/validate", json={"geometry": CITY})).json()
        point = (await c.post("/api/v1/aoi/validate", json={"geometry": {"type": "Point", "coordinates": [W, S]}})).json()
    assert small["geometry"] == admission.aoi_facts(DRAWN).canonical and _ring_is_ccw(small["geometry"]["coordinates"][0])
    assert small["discovery"]["eligible"] and small["analysis"]["sentinel2_ndvi"] == {"eligible": True, "max_km2": 25.0}
    assert 700 < city["area_km2"] < 800
    assert city["discovery"]["eligible"] and city["analysis"]["sentinel2_ndvi"]["eligible"] is False
    assert point["discovery"]["eligible"] and point["analysis"]["sentinel2_ndvi"]["eligible"] is False


@pytest.mark.parametrize("geometry", [
    {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]},  # bow-tie
    {"type": "Polygon", "coordinates": [[[200, 0], [1, 0], [1, 1], [200, 0]]]},  # out of range
    {"type": "Polygon", "coordinates": [[[W, S], [W, S], [W, S], [W, S]]]},  # collapses when de-duplicated
    {"type": "Polygon", "crs": {}, "coordinates": TYPED["coordinates"]},
    {"type": "GeometryCollection", "geometries": []},
])
async def test_invalid_geometry_is_a_422(geometry: dict[str, Any]) -> None:
    admission.reset()
    async with client() as c:
        r = await c.post("/api/v1/aoi/validate", json={"geometry": geometry})
    assert r.status_code == 422, r.text


async def test_geometry_never_travels_in_the_url() -> None:
    async with client() as c:
        assert (await c.get("/api/v1/aoi/validate")).status_code == 405


@pytest.mark.integration
async def test_analysis_needs_a_small_explicit_area_but_discovery_does_not(monkeypatch: pytest.MonkeyPatch) -> None:
    """T01: a city-scale area may be discovered, but an NDVI job needs <= 25 km²."""
    from tests.test_m01_access import _login
    from tests.test_m02_admission import (
        SMALL_FOOTPRINT,
        _experiment,
        _experiment_count,
        _investigation_with_version,
    )
    monkeypatch.setattr(settings, "max_job_pixels", 1e12)  # isolate the method limit from the pixel budget
    async with client() as c:
        a = await _login(c, f"t01-{id(c)}")
        inv, ver = await _investigation_with_version(a, SMALL_FOOTPRINT)
        r = await a.post("/api/v1/processing-experiments", {**_experiment(inv, ver), "aoi_version_id": None})
        assert r.status_code == 422 and "analysis area" in r.json()["detail"], r.text
        city = (await a.post(f"/api/v1/investigations/{inv}/aoi", {"name": "city", "geojson": CITY})).json()["aoi_id"]
        r = await a.post("/api/v1/processing-experiments", {**_experiment(inv, ver), "aoi_version_id": city})
        assert r.status_code == 422 and "25 km²" in r.json()["detail"], r.text
        assert await _experiment_count(inv) == 0  # refused before any insert
        assert (await a.post("/api/v1/processing-experiments", _experiment(inv, ver))).status_code == 201
        # The stored AOI is the canonical form, whatever the entry method.
        r = await a.post(f"/api/v1/investigations/{inv}/aoi", {"name": "drawn", "geojson": DRAWN})
        assert r.status_code == 201
        detail = (await a.get(f"/api/v1/investigations/{inv}")).json()
    import json
    stored = json.loads(detail["aoi"]["geometry_geojson"])
    ring = stored["coordinates"][0][0] if stored["type"] == "MultiPolygon" else stored["coordinates"][0]
    assert _ring_is_ccw(ring) and len(ring) == 5

"""M06-S2 temporal availability: gaps only from a complete search, usability only from a missingness
assessment, a provider failure reported as data, question periods never read as absence."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from bso.main import app
from bso.modules.blindspots.temporal import POLICIES, Period, Registered, Seen, assess
from httpx import ASGITransport, AsyncClient
from pystac_client.exceptions import APIError

from tests.test_m04_discovery import AOI, _items, provider  # noqa: F401  (fixture)

T0 = datetime(2026, 11, 1, tzinfo=UTC)
POL = POLICIES["sentinel-2-l2a"]


def d(n: float) -> datetime:
    return T0 + timedelta(days=n)


def run(**kw: Any) -> dict[str, Any]:
    args: dict[str, Any] = {"start": d(0), "end": d(20), "policy": POL, "outcome": "complete", "failure": None,
                            "items": [], "registered": [], "valid_share": {}, "periods": []}
    return assess(**{**args, **kw})


def test_gaps_longer_than_the_revisit_include_the_window_edges() -> None:
    r = run(items=[Seen(d(1), "a"), Seen(d(3), "b"), Seen(d(13), "c")])
    gaps = r["missing_opportunities"]
    assert gaps["status"] == "assessed"
    assert [(g["start"], g["days"]) for g in gaps["gaps"]] == [(d(3).isoformat(), 10.0), (d(13).isoformat(), 7.0)]
    assert all("not confirmed" in g["label"] for g in gaps["gaps"])
    assert run(outcome="no_matches")["missing_opportunities"]["gaps"][0]["days"] == 20.0
    on_cadence = [Seen(d(n) + timedelta(seconds=40), str(n)) for n in (0, 5, 10, 15, 20)]
    assert run(items=on_cadence)["missing_opportunities"]["gaps"] == []


def test_an_incomplete_or_failed_search_makes_no_gap_claim() -> None:
    for outcome in ("truncated", "provider_failure"):
        r = run(outcome=outcome, items=[Seen(d(1), "a")])
        assert r["missing_opportunities"] == {"status": "not_assessed", "reason": r["missing_opportunities"]["reason"], "gaps": []}
        assert r["search"]["complete"] is False
    assert "Narrow the window" in run(outcome="truncated")["missing_opportunities"]["reason"]
    assert run(policy=None)["missing_opportunities"]["status"] == "not_assessed"


def test_usability_comes_only_from_assessments_and_duplicates_group_by_key() -> None:
    r = run(items=[Seen(d(1), "a"), Seen(d(1), "a"), Seen(d(6), None), Seen(d(6), None), Seen(d(9), "c"), Seen(d(12), "e")],
            registered=[Registered("v1", d(1), "a"), Registered("v3", d(9), "c"), Registered("v4", d(12), "e"),
                        Registered("v9", d(30), "z")],  # outside the window: ignored
            valid_share={"v1": 0.0, "v3": 0.42, "v4": None})
    by = {(a["acquisition_key"], a["acquired_at"]): a for a in r["acquisitions"]}
    assert by[("a", d(1).isoformat())]["usability"] == "unusable"
    assert by[("c", d(9).isoformat())]["usability"] == "usable"
    assert by[("e", d(12).isoformat())]["usability"] == "not_assessed"  # unknown ≠ zero
    assert r["counts"] == {"acquisitions": 3, "unknown_identity": 2, "usable": 1, "unusable": 1, "not_assessed": 3}


def test_a_registered_scene_counts_even_when_the_provider_failed() -> None:
    r = run(outcome="provider_failure", failure={"error": "provider_timeout", "message": "x"},
            registered=[Registered("v1", d(2), "a")], valid_share={"v1": 0.9},
            periods=[Period("before", d(0), d(5)), Period("after", d(10), d(15))])
    assert r["acquisitions"][0]["returned_by_search"] is False and r["acquisitions"][0]["usability"] == "usable"
    assert [p["status"] for p in r["question_periods"]] == ["observed_usable", "unknown"]


def test_question_periods_are_not_observed_never_absent() -> None:
    r = run(items=[Seen(d(2), "a")], periods=[Period("flood", d(1), d(3)), Period("after", d(10), d(15))])
    assert [p["status"] for p in r["question_periods"]] == ["acquired_not_confirmed_usable", "not_observed"]


# --- endpoint -------------------------------------------------------------------------------------

BODY = {"provider": "earth_search", "collection": "sentinel2_l2a_collection1",
        "datetime": {"start": "2026-11-15T00:00:00Z", "end": "2026-11-30T23:59:59Z"}}


def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _login(c: AsyncClient) -> None:
    tok = (await c.post("/api/v1/auth/token", data={"username": f"m06t-{uuid4().hex[:8]}"})).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"


async def _investigation(c: AsyncClient, aoi: bool = True) -> str:
    await _login(c)
    r = await c.post("/api/v1/investigations", json={"slug": f"m06t-{uuid4().hex[:8]}", "title": "temporal"})
    assert r.status_code == 201, r.text
    inv = r.json()["investigation_id"]
    if aoi:
        assert (await c.post(f"/api/v1/investigations/{inv}/aoi", json={"name": "a", "geojson": AOI})).status_code == 201
    return str(inv)


@pytest.mark.integration
async def test_endpoint_complete_truncated_and_failed(provider: Any) -> None:  # noqa: F811
    async with _client() as c:
        inv = await _investigation(c)
        url = f"/api/v1/investigations/{inv}/temporal-availability"
        fake = provider(_items(3), page=10)
        r = (await c.post(url, json={**BODY, "periods": [{"label": "late", "start": "2026-11-29T00:00:00Z",
                                                            "end": "2026-11-30T00:00:00Z"}]})).json()
        assert r["search"]["outcome"] == "complete" and r["missing_opportunities"]["status"] == "assessed"
        assert r["record"]["cloud_filter"] == "not_applied" and r["record"]["provider_endpoint"].startswith("https://")
        assert all(a["usability"] == "not_assessed" for a in r["acquisitions"])
        assert len(r["question_periods"]) == 1
        search_calls = [p for h, p in fake.calls if h.endswith("/search")]
        assert search_calls and all("filter" not in (p or {}) and "query" not in (p or {}) for p in search_calls)

        provider(_items(150), page=100)
        r = (await c.post(url, json=BODY)).json()
        assert r["search"]["outcome"] == "truncated" and r["missing_opportunities"]["gaps"] == []

        provider(_items(1), page=10).fail_with = APIError("boom")
        r = await c.post(url, json=BODY)
        assert r.status_code == 200 and r.json()["search"]["outcome"] == "provider_failure"
        assert r.json()["missing_opportunities"]["status"] == "not_assessed"


@pytest.mark.integration
async def test_endpoint_refusals(provider: Any) -> None:  # noqa: F811
    provider(_items(1))
    async with _client() as c:
        inv = await _investigation(c, aoi=False)
        url = f"/api/v1/investigations/{inv}/temporal-availability"
        assert (await c.post(url, json=BODY)).status_code == 409
        outside = {"label": "x", "start": "2026-10-01T00:00:00Z", "end": "2026-10-02T00:00:00Z"}
        assert (await c.post(url, json={**BODY, "periods": [outside]})).status_code == 422
        assert (await c.post(url, json={**BODY, "collection": "nope"})).status_code == 422

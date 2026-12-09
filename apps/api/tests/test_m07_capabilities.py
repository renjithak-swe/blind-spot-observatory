"""M07: registry validity, requirements persist beside untouched wording, deterministic groups."""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.modules.capabilities.registry import Entry, load_registry
from pydantic import ValidationError

from tests.auth_helpers import dev_token


def test_registry_loads_with_digest_and_is_not_validated():
    r = load_registry()
    assert r.validation_status == "NOT_VALIDATED" and len(r.digest) == 64 and r.entries


def test_creative_entry_cannot_carry_measurement_inference():
    base = {"id": "x", "kind": "creative", "label": "x", "observable_properties": [], "mechanism": "m", "spatial_support": "s",
            "temporal_support": "t", "preconditions": [], "limitations": [], "supported_inference": ["a count"],
            "unsupported_inference": [], "evidence_requirements": [], "references": []}
    with pytest.raises(ValidationError):
        Entry.model_validate(base)


@pytest.mark.integration
class TestWaysOfKnowing:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            self.client = client
            client.headers["Authorization"] = f"Bearer {dev_token(client, 'test')}"
            r = client.post("/api/v1/investigations", json={"slug": f"m07-{uuid4().hex[:8]}", "title": "M07", "questions": ["Why does the lake look different?"]})
            assert r.status_code == 201, r.text
            self.inv = r.json()["investigation_id"]
            yield

    def test_requirements_are_a_new_version_and_original_wording_is_kept(self):
        r = self.client.post(f"/api/v1/investigations/{self.inv}/questions", json={
            "question_text": "Why does the lake look different?", "requirements": {"observable_property": "water_quality", "scale": "whole lake"}})
        assert r.status_code == 201 and r.json()["version_number"] == 2
        q = self.client.get(f"/api/v1/investigations/{self.inv}/questions").json()["original"]
        assert [x["requirements"] for x in q] == [None, {"place": None, "time": None, "observable_property": "water_quality", "scale": "whole lake", "missing_evidence": []}]
        assert q[0]["text"] == "Why does the lake look different?"

    def test_unknown_property_is_rejected(self):
        r = self.client.post(f"/api/v1/investigations/{self.inv}/questions", json={"question_text": "q", "requirements": {"observable_property": "mood"}})
        assert r.status_code == 422
        assert self.client.get(f"/api/v1/investigations/{self.inv}/ways-of-knowing?observable_property=mood").status_code == 422

    def test_groups_are_distinct_and_nothing_is_invented(self):
        d = self.client.get(f"/api/v1/investigations/{self.inv}/ways-of-knowing?observable_property=water_extent").json()
        assert d["registry"]["validation_status"] == "NOT_VALIDATED" and len(d["registry"]["digest"]) == 64
        assert [e["id"] for e in d["potentially_relevant_datasets"]] == ["optical_multispectral"]  # the one connected source
        assert {e["id"] for e in d["complementary_methods_not_connected"]} == {"sar_radar", "landsat_optical"}
        assert [e["id"] for e in d["needs_fieldwork"]] == ["drone_survey"]
        assert d["existing_evidence"] == [] and d["inputs"]["spatial_missingness_assessments"] == 0

    def test_water_quality_is_unresolved_for_remote_sensing_and_points_to_people_and_fieldwork(self):
        d = self.client.get(f"/api/v1/investigations/{self.inv}/ways-of-knowing?observable_property=water_quality").json()
        assert d["potentially_relevant_datasets"] == []
        assert any("No connected data source" in u for u in d["unresolved"])
        assert [e["id"] for e in d["needs_fieldwork"]] == ["field_water_sampling"]
        situated = [e for e in d["collaboration_opportunities"] if e["id"] == "situated_knowledge"][0]
        assert situated["supported_inference"] == [] and situated["availability"] == "participation"

    def test_public_projection_needs_no_investigation_and_states_unused_inputs(self):
        d = self.client.get("/api/v1/ways-of-knowing?observable_property=water_quality", headers={"Authorization": ""}).json()
        assert d["existing_evidence"] == [] and d["inputs"]["spatial_missingness_assessments"] is None
        assert any(x.startswith("temporal_gap_assessment") for x in d["inputs"]["not_used"]) and d["grounding"] == "general"
        assert all(x["state"] == "unknown" and x["basis"] == "none" for x in d["signals"] if x["id"] != "resolution")
        assert {e["pathway"] for e in d["all_methods"]} == {"field_measurement", "situated"}
        assert self.client.get("/api/v1/ways-of-knowing?observable_property=mood", headers={"Authorization": ""}).status_code == 422

    def test_no_property_chosen_is_stated_not_empty(self):
        d = self.client.get(f"/api/v1/investigations/{self.inv}/ways-of-knowing").json()
        assert d["unresolved"] and d["observable_property"] is None

    def test_guest_cannot_write_a_question(self):
        r = self.client.post(f"/api/v1/investigations/{self.inv}/questions", json={"question_text": "q"}, headers={"Authorization": ""})
        assert r.status_code in (401, 403)


# ---- question-specific, assessment-grounded recommendations (D-B-3): pure rules, deterministic ----
from types import SimpleNamespace  # noqa: E402
from bso.modules.capabilities.router import _derive_signals, _recommend  # noqa: E402
from bso.modules.catalogue.router import get_providers_config  # noqa: E402


def _state(signals):
    return {x["id"]: (x["state"], x["basis"]) for x in signals}


def test_signals_unknown_without_assessments_never_zero():
    assert _state(_derive_signals(None, None, None, None)) == {
        "obscured": ("unknown", "none"), "coverage_gap": ("unknown", "none"), "temporal_gaps": ("unknown", "none"), "resolution": ("unknown", "none")}


def test_signals_from_shares_and_temporal_and_stated_needs():
    shares = {"valid": 0.5, "obscured": 0.3, "unknown": 0.05, "nodata": 0.0, "outside_footprint": 0.15}
    t = SimpleNamespace(outcome="complete", gap_count=2, longest_gap_days=18, retrieved_at=__import__("datetime").datetime(2026, 12, 9))
    st = _state(_derive_signals(shares, "2026-04-10", t, {"missing_evidence": ["Higher-resolution imagery"]}))
    assert st == {"obscured": ("present", "computed"), "coverage_gap": ("absent", "computed"), "temporal_gaps": ("present", "computed"), "resolution": ("present", "user_stated")}
    truncated = SimpleNamespace(outcome="truncated", gap_count=None, longest_gap_days=None, retrieved_at=t.retrieved_at)
    assert _state(_derive_signals(shares, None, truncated, None))["temporal_gaps"] == ("unknown", "none")  # an incomplete search makes no gap claim


def test_materially_different_assessments_give_different_recommendations():
    providers = get_providers_config()
    cloudy = _derive_signals({"valid": 0.4, "obscured": 0.5, "unknown": 0.1}, "2026-04-10", None, None)
    clear = _derive_signals({"valid": 0.97, "obscured": 0.02, "unknown": 0.01}, "2026-04-10", None, None)
    a = _recommend("water_extent", providers, [], 1, cloudy, None)
    b = _recommend("water_extent", providers, [], 1, clear, None)
    assert a["grounding"] == b["grounding"] == "investigation"
    radar = lambda d: next(e for e in d["all_methods"] if e["id"] == "sar_radar")["rationale"]  # noqa: E731
    assert radar(a) and radar(a)[0]["signal"] == "obscured" and radar(a)[0]["basis"] == "computed"
    assert radar(b) == []
    # methods that address a present signal sort first within their group
    assert [e["id"] for e in a["needs_fieldwork"]][0] == "drone_survey"


def test_user_stated_need_is_labelled_as_such_and_unmapped_chips_are_not_interpreted():
    sig = _derive_signals(None, None, None, {"missing_evidence": ["Longer time series", "Inflow records"]})
    r = _recommend(None, get_providers_config(), [], 0, sig, {"missing_evidence": ["Water quality", "Inflow records"]})
    assert _state(sig)["temporal_gaps"] == ("present", "user_stated") and r["grounding"] == "general"
    assert r["suggested_properties"] == ["water_quality"]  # offered, never applied without the person choosing it

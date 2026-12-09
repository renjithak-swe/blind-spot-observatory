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
        assert "temporal_gaps" in d["inputs"]["not_used"] and "missingness_class_shares" in d["inputs"]["not_used"]
        assert {e["pathway"] for e in d["all_methods"]} == {"field_measurement", "situated"}
        assert self.client.get("/api/v1/ways-of-knowing?observable_property=mood", headers={"Authorization": ""}).status_code == 422

    def test_no_property_chosen_is_stated_not_empty(self):
        d = self.client.get(f"/api/v1/investigations/{self.inv}/ways-of-knowing").json()
        assert d["unresolved"] and d["observable_property"] is None

    def test_guest_cannot_write_a_question(self):
        r = self.client.post(f"/api/v1/investigations/{self.inv}/questions", json={"question_text": "q"}, headers={"Authorization": ""})
        assert r.status_code in (401, 403)

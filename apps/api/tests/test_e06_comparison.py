"""E06 — Comparison assessment and disagreement API integration tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.config import settings as _settings

from tests.auth_helpers import dev_token

_MINIMAL_ASSESSMENT = {
    "purpose": "Cross-sensor NDVI comparison for Bellandur 2024-Q1",
    "suitability": "CONDITIONAL",
    "temporal_assessment": {"temporal_gap_days": 12, "assessment": "ACCEPTABLE"},
    "spatial_assessment": {"common_valid_area_fraction": 0.72, "comparison_grid_m": 30},
    "spectral_assessment": {"nir_band_match": "CLOSE", "red_band_match": "DIRECT"},
    "processing_assessment": {"both_l2a": True, "baseline_offset_applied": True},
    "quality_assessment": {"min_valid_pixels": 0.6, "cloud_mask_policy": "SCL_6"},
    "measurement_support_assessment": {"support": "CONDITIONAL"},
    "rationale": "Acceptable temporal gap; both L2A with matching bands.",
}


@pytest.mark.integration
class TestComparisonEndpoints:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            self.client = client
            self.client.headers["Authorization"] = f"Bearer {dev_token(self.client, 'test')}"
            yield

    @pytest.fixture
    async def seeded(self):
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
        from sqlalchemy.pool import NullPool

        engine = create_async_engine(
            _settings.database_url,
            poolclass=NullPool,
        )
        factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

        inv_id = uuid4()
        ev_id_a, ev_id_b = uuid4(), uuid4()
        acq_id_a, acq_id_b = uuid4(), uuid4()
        ver_id_a, ver_id_b = uuid4(), uuid4()

        async with factory() as s:
            async with s.begin():
                await s.execute(
                    text("INSERT INTO bso.investigation (id, slug, title, status, owner_actor_id)"
                         " VALUES (CAST(:id AS uuid), :slug, :title, 'ACTIVE', (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'test'))"),
                    {"id": str(inv_id), "slug": f"e06-{inv_id}", "title": "E06"},
                )
                for ev_id, acq_id, ver_id, ver_num in [
                    (ev_id_a, acq_id_a, ver_id_a, 1),
                    (ev_id_b, acq_id_b, ver_id_b, 1),
                ]:
                    await s.execute(
                        text("INSERT INTO bso.evidence (id, title, evidence_kind, epistemic_class)"
                             " VALUES (CAST(:id AS uuid), 'e06', 'SOURCE_OBSERVATION', 'EMPIRICAL')"),
                        {"id": str(ev_id)},
                    )
                    await s.execute(
                        text("INSERT INTO bso.investigation_evidence (investigation_id, evidence_id)"
                             " VALUES (CAST(:inv AS uuid), CAST(:ev AS uuid))"),
                        {"inv": str(inv_id), "ev": str(ev_id)},
                    )
                    await s.execute(
                        text("INSERT INTO bso.acquisition (id) VALUES (CAST(:id AS uuid))"),
                        {"id": str(acq_id)},
                    )
                    await s.execute(
                        text("INSERT INTO bso.evidence_version"
                             " (id, evidence_id, version_number, acquisition_id)"
                             " VALUES (CAST(:id AS uuid), CAST(:ev AS uuid), :vn, CAST(:acq AS uuid))"),
                        {"id": str(ver_id), "ev": str(ev_id), "vn": ver_num, "acq": str(acq_id)},
                    )

        async with factory() as _s:  # noqa: SIM117 (CLAUDE.md session pattern)
            async with _s.begin():
                # Versions seeded by raw SQL: scope them to this investigation as registration does.
                await _s.execute(
                    text("INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id)"
                         " SELECT ie.investigation_id, v.id FROM bso.investigation_evidence ie"
                         " JOIN bso.evidence_version v ON v.evidence_id = ie.evidence_id"
                         " WHERE ie.investigation_id = CAST(:inv AS uuid) ON CONFLICT DO NOTHING"),
                    {"inv": str(inv_id)},
                )

        try:
            yield {
                "investigation_id": inv_id,
                "version_a": ver_id_a,
                "version_b": ver_id_b,
                "evidence_a": ev_id_a,
                "evidence_b": ev_id_b,
                "acquisition_a": acq_id_a,
                "acquisition_b": acq_id_b,
            }
        finally:
            async with factory() as s:
                async with s.begin():
                    # claim_disagreement_link rows, disagreements, comparison_inputs, assessments
                    await s.execute(
                        text("DELETE FROM bso.investigation_evidence_version WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("""DELETE FROM bso.claim_disagreement_link
                                WHERE disagreement_id IN (
                                    SELECT d.id FROM bso.disagreement d
                                    JOIN bso.comparison_assessment ca ON ca.id = d.comparison_assessment_id
                                    WHERE ca.investigation_id = CAST(:inv AS uuid))"""),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("""DELETE FROM bso.disagreement
                                WHERE comparison_assessment_id IN (
                                    SELECT id FROM bso.comparison_assessment
                                    WHERE investigation_id = CAST(:inv AS uuid))"""),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("""DELETE FROM bso.comparison_input
                                WHERE comparison_assessment_id IN (
                                    SELECT id FROM bso.comparison_assessment
                                    WHERE investigation_id = CAST(:inv AS uuid))"""),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.comparison_assessment WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    # claims created during test (linked to investigation)
                    await s.execute(
                        text("""DELETE FROM bso.claim_evidence_link
                                WHERE claim_id IN (
                                    SELECT id FROM bso.claim WHERE investigation_id = CAST(:inv AS uuid))"""),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.claim WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    for ver_id in [ver_id_a, ver_id_b]:
                        await s.execute(
                            text("DELETE FROM bso.evidence_version WHERE id = CAST(:id AS uuid)"),
                            {"id": str(ver_id)},
                        )
                    for acq_id in [acq_id_a, acq_id_b]:
                        await s.execute(
                            text("DELETE FROM bso.acquisition WHERE id = CAST(:id AS uuid)"),
                            {"id": str(acq_id)},
                        )
                    await s.execute(
                        text("DELETE FROM bso.investigation_evidence WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    for ev_id in [ev_id_a, ev_id_b]:
                        await s.execute(
                            text("DELETE FROM bso.evidence WHERE id = CAST(:id AS uuid)"),
                            {"id": str(ev_id)},
                        )
                    await s.execute(
                        text("DELETE FROM bso.investigation WHERE id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
            await engine.dispose()

    # ------------------------------------------------------------------
    # Comparison assessment tests
    # ------------------------------------------------------------------

    def test_create_assessment_unknown_investigation_returns_404(self):
        resp = self.client.post("/api/v1/comparison-assessments", json={
            **_MINIMAL_ASSESSMENT,
            "investigation_id": str(uuid4()),
            "inputs": [
                {"evidence_version_id": str(uuid4())},
                {"evidence_version_id": str(uuid4())},
            ],
        })
        assert resp.status_code == 404

    def test_create_assessment_invalid_suitability_returns_422(self):
        resp = self.client.post("/api/v1/comparison-assessments", json={
            **_MINIMAL_ASSESSMENT,
            "investigation_id": str(uuid4()),
            "suitability": "MAYBE",
            "inputs": [
                {"evidence_version_id": str(uuid4())},
                {"evidence_version_id": str(uuid4())},
            ],
        })
        assert resp.status_code == 422

    def test_create_assessment_fewer_than_two_inputs_returns_422(self):
        resp = self.client.post("/api/v1/comparison-assessments", json={
            **_MINIMAL_ASSESSMENT,
            "investigation_id": str(uuid4()),
            "inputs": [{"evidence_version_id": str(uuid4())}],
        })
        assert resp.status_code == 422

    def test_get_assessment_not_found_returns_404(self):
        resp = self.client.get(f"/api/v1/comparison-assessments/{uuid4()}")
        assert resp.status_code == 404

    def test_list_assessments_unknown_investigation_returns_404(self):
        resp = self.client.get(f"/api/v1/investigations/{uuid4()}/comparison-assessments")
        assert resp.status_code == 404

    async def test_create_assessment_and_disagreement_full_flow(self, seeded):
        inv_id = seeded["investigation_id"]
        ver_a = seeded["version_a"]
        ver_b = seeded["version_b"]

        # Create assessment
        resp = self.client.post("/api/v1/comparison-assessments", json={
            **_MINIMAL_ASSESSMENT,
            "investigation_id": str(inv_id),
            "inputs": [
                {"evidence_version_id": str(ver_a), "input_role": "sentinel2_q1"},
                {"evidence_version_id": str(ver_b), "input_role": "sentinel2_q2"},
            ],
        })
        assert resp.status_code == 201, resp.text
        ca_id = resp.json()["assessment_id"]

        # Fetch assessment
        resp2 = self.client.get(f"/api/v1/comparison-assessments/{ca_id}")
        assert resp2.status_code == 200
        detail = resp2.json()
        assert detail["suitability"] == "CONDITIONAL"
        assert len(detail["inputs"]) == 2

        # List for investigation
        resp3 = self.client.get(f"/api/v1/investigations/{inv_id}/comparison-assessments")
        assert resp3.status_code == 200
        assert any(a["id"] == ca_id for a in resp3.json())

        # Create disagreement
        resp4 = self.client.post(
            f"/api/v1/comparison-assessments/{ca_id}/disagreements",
            json={
                "disagreement_type": "SENSOR_DISAGREEMENT",
                "metric_results": {
                    "mean_ndvi_difference": -0.11,
                    "rmse": 0.14,
                    "grid_resolution_m": 30,
                    "valid_pixel_mask": "SCL_6_both",
                },
                "interpretation": "Sentinel-2 acquisition gap produces systematic NDVI shift",
            },
        )
        assert resp4.status_code == 201, resp4.text
        dis_id = resp4.json()["disagreement_id"]

        # List disagreements
        resp5 = self.client.get(f"/api/v1/comparison-assessments/{ca_id}/disagreements")
        assert resp5.status_code == 200
        assert any(d["id"] == dis_id for d in resp5.json())

        # Fetch disagreement detail
        resp6 = self.client.get(f"/api/v1/disagreements/{dis_id}")
        assert resp6.status_code == 200
        dis = resp6.json()
        assert dis["disagreement_type"] == "SENSOR_DISAGREEMENT"
        assert dis["status"] == "IDENTIFIED"
        assert dis["metric_results"]["rmse"] == pytest.approx(0.14)

        # Create a claim and link it to the disagreement
        claim_resp = self.client.post(f"/api/v1/investigations/{inv_id}/claims", json={
            "statement": "Sensor disagreement in NDVI exceeds threshold of ecological significance",
            "epistemic_class": "INFERRED",
        })
        assert claim_resp.status_code == 201
        claim_id = claim_resp.json()["claim_id"]

        link_resp = self.client.post(f"/api/v1/disagreements/{dis_id}/claim-links", json={
            "claim_id": claim_id,
            "relationship_type": "CORROBORATED_BY",
            "rationale": "Disagreement magnitude suggests real ecological difference or processing artefact",
        })
        assert link_resp.status_code == 201

        # Disagreement should now show the claim link
        resp7 = self.client.get(f"/api/v1/disagreements/{dis_id}")
        links = resp7.json()["claim_links"]
        assert any(lnk["claim_id"] == claim_id for lnk in links)

    def test_create_disagreement_unknown_assessment_returns_404(self):
        resp = self.client.post(
            f"/api/v1/comparison-assessments/{uuid4()}/disagreements",
            json={
                "disagreement_type": "SENSOR_DISAGREEMENT",
                "metric_results": {},
            },
        )
        assert resp.status_code == 404

    def test_create_disagreement_invalid_type_returns_422(self):
        resp = self.client.post(
            f"/api/v1/comparison-assessments/{uuid4()}/disagreements",
            json={
                "disagreement_type": "MADE_UP_TYPE",
                "metric_results": {},
            },
        )
        assert resp.status_code == 422

    def test_get_disagreement_not_found_returns_404(self):
        resp = self.client.get(f"/api/v1/disagreements/{uuid4()}")
        assert resp.status_code == 404

"""E04 — increment 1: processing experiment + job API tests.

Fast unit tests (no DB) + integration tests (require live DB).
Run integration tests with:  uv run pytest tests/test_e04_processing_api.py -v -m integration
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.config import settings as _settings
from bso.modules.processing.fingerprint import config_hash, request_fingerprint

from tests.auth_helpers import dev_token

# ---------------------------------------------------------------------------
# Unit tests — no DB
# ---------------------------------------------------------------------------

class TestFingerprint:
    def test_config_hash_deterministic(self) -> None:
        h1 = config_hash("sentinel2_ndvi", "1.0.0", {"cloud_mask": "strict"}, [], None)
        h2 = config_hash("sentinel2_ndvi", "1.0.0", {"cloud_mask": "strict"}, [], None)
        assert h1 == h2
        assert len(h1) == 64

    def test_config_hash_input_order_independent(self) -> None:
        a = uuid4()
        b = uuid4()
        h1 = config_hash("op", "1", {}, [a, b], None)
        h2 = config_hash("op", "1", {}, [b, a], None)
        assert h1 == h2  # sorted() makes order independent

    def test_config_hash_different_params_differ(self) -> None:
        h1 = config_hash("op", "1", {"k": 1}, [], None)
        h2 = config_hash("op", "1", {"k": 2}, [], None)
        assert h1 != h2

    def test_changed_inputs_give_a_new_fingerprint(self) -> None:
        """T34: a different input version is a different experiment definition."""
        a, b = uuid4(), uuid4()
        assert config_hash("op", "1", {}, [a], None) != config_hash("op", "1", {}, [b], None)

    def test_ordered_operations_keep_input_order_in_the_fingerprint(self) -> None:
        a, b = uuid4(), uuid4()  # later − earlier is not earlier − later
        assert config_hash("ndvi_difference", "1.0.0", {}, [a, b], None, ordered=True) != \
            config_hash("ndvi_difference", "1.0.0", {}, [b, a], None, ordered=True)

    def test_request_fingerprint_stable(self) -> None:
        fp = request_fingerprint({"experiment_id": "abc"})
        assert fp == request_fingerprint({"experiment_id": "abc"})
        assert len(fp) == 64


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------

TEST_DSN = _settings.database_url.replace("+asyncpg", "", 1)


@pytest.mark.integration
class TestProcessingEndpoints:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            self.client = client
            self.client.headers["Authorization"] = f"Bearer {dev_token(self.client, 'test')}"
            yield

    @pytest.fixture
    async def seeded_ids(self):
        """Seed committed test rows; clean up all test-created rows after the test."""
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
        from sqlalchemy.pool import NullPool

        engine = create_async_engine(
            _settings.database_url,
            poolclass=NullPool,
        )
        factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

        inv_id = uuid4()
        ev_id = uuid4()
        acq_id = uuid4()
        ver_id = uuid4()
        aoi_id = uuid4()

        # Commit seed data so the TestClient's connection can see it
        async with factory() as session:
            async with session.begin():
                await session.execute(
                    text("""INSERT INTO bso.investigation (id, slug, title, status, owner_actor_id)
                            VALUES (CAST(:id AS uuid), :slug, :title, 'ACTIVE', (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'test'))"""),
                    {"id": str(inv_id), "slug": f"e04-{inv_id}", "title": "E04 test"},
                )
                await session.execute(
                    text("""INSERT INTO bso.evidence (id, title, evidence_kind, epistemic_class)
                            VALUES (CAST(:id AS uuid), 'test', 'SOURCE_OBSERVATION', 'EMPIRICAL')"""),
                    {"id": str(ev_id)},
                )
                await session.execute(
                    text("INSERT INTO bso.investigation_evidence (investigation_id, evidence_id)"
                         " VALUES (CAST(:inv AS uuid), CAST(:ev AS uuid))"),
                    {"inv": str(inv_id), "ev": str(ev_id)},
                )
                await session.execute(
                    text("INSERT INTO bso.acquisition (id) VALUES (CAST(:id AS uuid))"),
                    {"id": str(acq_id)},
                )
                await session.execute(
                    text("""INSERT INTO bso.evidence_version
                            (id, evidence_id, version_number, acquisition_id)
                            VALUES (CAST(:id AS uuid), CAST(:ev_id AS uuid), 1, CAST(:acq_id AS uuid))"""),
                    {"id": str(ver_id), "ev_id": str(ev_id), "acq_id": str(acq_id)},
                )
                await session.execute(  # M03-S1: NDVI needs an analysis area (~0.8 km²)
                    text("""INSERT INTO bso.area_of_interest (id, investigation_id, version_number, name, geometry)
                            VALUES (CAST(:id AS uuid), CAST(:inv AS uuid), 1, 'analysis', ST_Multi(ST_GeomFromText(
                            'POLYGON((77.601 12.901, 77.609 12.901, 77.609 12.909, 77.601 12.909, 77.601 12.901))', 4326)))"""),
                    {"id": str(aoi_id), "inv": str(inv_id)},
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
            yield {"investigation_id": inv_id, "evidence_version_id": ver_id, "aoi_id": aoi_id}
        finally:
            # Clean up in FK-safe reverse order; handle any experiments/jobs created by the test
            async with factory() as session:
                async with session.begin():
                    await session.execute(
                        text("DELETE FROM bso.investigation_evidence_version WHERE investigation_id = CAST(:inv_id AS uuid)"),
                        {"inv_id": str(inv_id)},
                    )
                    await session.execute(
                        text("""DELETE FROM bso.processing_job WHERE experiment_id IN (
                                    SELECT id FROM bso.processing_experiment
                                    WHERE investigation_id = CAST(:inv_id AS uuid))"""),
                        {"inv_id": str(inv_id)},
                    )
                    await session.execute(
                        text("""DELETE FROM bso.processing_experiment_input WHERE experiment_id IN (
                                    SELECT id FROM bso.processing_experiment
                                    WHERE investigation_id = CAST(:inv_id AS uuid))"""),
                        {"inv_id": str(inv_id)},
                    )
                    await session.execute(
                        text("DELETE FROM bso.processing_experiment WHERE investigation_id = CAST(:inv_id AS uuid)"),
                        {"inv_id": str(inv_id)},
                    )
                    await session.execute(
                        text("DELETE FROM bso.area_of_interest WHERE investigation_id = CAST(:inv_id AS uuid)"),
                        {"inv_id": str(inv_id)},
                    )
                    await session.execute(
                        text("DELETE FROM bso.investigation_evidence WHERE investigation_id = CAST(:inv_id AS uuid)"),
                        {"inv_id": str(inv_id)},
                    )
                    await session.execute(
                        text("DELETE FROM bso.evidence_version WHERE id = CAST(:ver_id AS uuid)"),
                        {"ver_id": str(ver_id)},
                    )
                    await session.execute(
                        text("DELETE FROM bso.acquisition WHERE id = CAST(:acq_id AS uuid)"),
                        {"acq_id": str(acq_id)},
                    )
                    await session.execute(
                        text("DELETE FROM bso.evidence WHERE id = CAST(:ev_id AS uuid)"),
                        {"ev_id": str(ev_id)},
                    )
                    await session.execute(
                        text("DELETE FROM bso.investigation WHERE id = CAST(:inv_id AS uuid)"),
                        {"inv_id": str(inv_id)},
                    )
            await engine.dispose()

    async def test_numeric_difference_of_source_observations_is_refused_with_reasons(self, seeded_ids):
        """T05: the server decides compatibility; raw scenes are not quantities (M05-S2)."""
        ver = seeded_ids["evidence_version_id"]
        r = self.client.post("/api/v1/processing-experiments", json={
            "investigation_id": str(seeded_ids["investigation_id"]), "name": "diff",
            "operation_name": "ndvi_difference", "operation_version": "1.0.0", "aoi_version_id": str(seeded_ids["aoi_id"]),
            "inputs": [{"evidence_version_id": str(ver), "input_role": "earlier", "input_order": 0},
                       {"evidence_version_id": str(ver), "input_role": "later", "input_order": 1}]})
        assert r.status_code == 422 and r.json()["detail"]["code"] == "comparison_incompatible"
        reasons = r.json()["detail"]["reasons"]
        assert "the same evidence version twice" in reasons
        assert any("not a computed quantity" in x for x in reasons)
        c = self.client.get(f"/api/v1/evidence-versions/{ver}/compatibility/{ver}")
        assert c.status_code == 200 and c.json()["quantitative"]["allowed"] is False
        assert c.json()["visual"]["allowed"] is True
        assert self.client.get(f"/api/v1/evidence-versions/{uuid4()}/compatibility/{ver}").status_code == 404

    def test_create_experiment_unknown_investigation_returns_404(self):
        resp = self.client.post(
            "/api/v1/processing-experiments",
            json={
                "investigation_id": str(uuid4()),
                "name": "test",
                "operation_name": "sentinel2_ndvi",
                "operation_version": "1.0.0",
                "parameters": {},
                "inputs": [{"evidence_version_id": str(uuid4()), "input_role": "nir"}],
            },
        )
        assert resp.status_code == 404

    def test_create_experiment_no_inputs_returns_422(self):
        resp = self.client.post(
            "/api/v1/processing-experiments",
            json={
                "investigation_id": str(uuid4()),
                "name": "test",
                "operation_name": "sentinel2_ndvi",
                "operation_version": "1.0.0",
                "parameters": {},
                "inputs": [],
            },
        )
        assert resp.status_code == 422

    async def test_create_experiment_and_queue_job(self, seeded_ids):
        inv_id = seeded_ids["investigation_id"]
        ver_id = seeded_ids["evidence_version_id"]
        aoi_id = seeded_ids["aoi_id"]

        # Create experiment
        resp = self.client.post(
            "/api/v1/processing-experiments",
            json={
                "investigation_id": str(inv_id),
                "aoi_version_id": str(aoi_id),
                "name": "NDVI test",
                "operation_name": "sentinel2_ndvi",
                "operation_version": "1.0.0",
                "parameters": {"cloud_mask_policy": "strict"},
                "inputs": [
                    {"evidence_version_id": str(ver_id), "input_role": "source", "input_order": 0},
                ],
            },
        )
        assert resp.status_code == 201, resp.text
        exp = resp.json()
        assert "experiment_id" in exp
        assert len(exp["config_hash"]) == 64

        # Queue a job
        exp_id = exp["experiment_id"]
        ikey = f"test-{uuid4()}"
        resp2 = self.client.post(
            f"/api/v1/processing-experiments/{exp_id}/jobs",
            headers={"Idempotency-Key": ikey},
        )
        assert resp2.status_code == 202, resp2.text
        job = resp2.json()
        assert job["status"] == "QUEUED"
        assert job["was_existing"] is False

        # Idempotent repeat — returns same job
        resp3 = self.client.post(
            f"/api/v1/processing-experiments/{exp_id}/jobs",
            headers={"Idempotency-Key": ikey},
        )
        assert resp3.status_code == 202
        assert resp3.json()["job_id"] == job["job_id"]
        assert resp3.json()["was_existing"] is True

    async def test_queue_job_missing_idempotency_key_returns_422(self, seeded_ids):
        inv_id = seeded_ids["investigation_id"]
        ver_id = seeded_ids["evidence_version_id"]
        aoi_id = seeded_ids["aoi_id"]

        # Create experiment first
        resp = self.client.post(
            "/api/v1/processing-experiments",
            json={
                "investigation_id": str(inv_id),
                "aoi_version_id": str(aoi_id),
                "name": "test",
                "operation_name": "sentinel2_ndvi",
                "operation_version": "1.0.0",
                "parameters": {},
                "inputs": [{"evidence_version_id": str(ver_id), "input_role": "source"}],
            },
        )
        assert resp.status_code == 201
        exp_id = resp.json()["experiment_id"]

        resp2 = self.client.post(f"/api/v1/processing-experiments/{exp_id}/jobs")
        assert resp2.status_code == 422

    def test_get_job_not_found_returns_404(self):
        resp = self.client.get(f"/api/v1/processing-jobs/{uuid4()}")
        assert resp.status_code == 404

    def test_get_manifest_not_found_returns_404(self):
        resp = self.client.get(f"/api/v1/processing-experiments/{uuid4()}/manifest")
        assert resp.status_code == 404

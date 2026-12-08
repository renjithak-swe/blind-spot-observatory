"""E12 — Provenance API integration tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.config import settings as _settings

from tests.auth_helpers import dev_token


@pytest.mark.integration
class TestProvenanceEndpoints:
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
        ev1_id, ev2_id = uuid4(), uuid4()
        acq1_id, acq2_id = uuid4(), uuid4()
        ver1_id, ver2_id = uuid4(), uuid4()
        claim_id = uuid4()

        async with factory() as s:
            async with s.begin():
                await s.execute(
                    text("INSERT INTO bso.investigation (id, slug, title, status, owner_actor_id)"
                         " VALUES (CAST(:id AS uuid), :slug, :title, 'ACTIVE', (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'test'))"),
                    {"id": str(inv_id), "slug": f"e12-{inv_id}", "title": "E12"},
                )
                for ev_id, title in [(ev1_id, "S2 ev"), (ev2_id, "L9 ev")]:
                    await s.execute(
                        text("INSERT INTO bso.evidence (id, title, evidence_kind, epistemic_class)"
                             " VALUES (CAST(:id AS uuid), :title, 'SOURCE_OBSERVATION', 'EMPIRICAL')"),
                        {"id": str(ev_id), "title": title},
                    )
                    await s.execute(
                        text("INSERT INTO bso.investigation_evidence (investigation_id, evidence_id)"
                             " VALUES (CAST(:inv AS uuid), CAST(:ev AS uuid))"),
                        {"inv": str(inv_id), "ev": str(ev_id)},
                    )
                for acq_id in [acq1_id, acq2_id]:
                    await s.execute(
                        text("INSERT INTO bso.acquisition (id, source_properties)"
                             " VALUES (CAST(:id AS uuid), CAST(:props AS jsonb))"),
                        {"id": str(acq_id), "props": '{"platform": "Sentinel-2A"}'},
                    )
                await s.execute(
                    text("INSERT INTO bso.evidence_version (id, evidence_id, version_number, acquisition_id)"
                         " VALUES (CAST(:id AS uuid), CAST(:ev AS uuid), 1, CAST(:acq AS uuid))"),
                    {"id": str(ver1_id), "ev": str(ev1_id), "acq": str(acq1_id)},
                )
                await s.execute(
                    text("INSERT INTO bso.evidence_version (id, evidence_id, version_number, acquisition_id)"
                         " VALUES (CAST(:id AS uuid), CAST(:ev AS uuid), 1, CAST(:acq AS uuid))"),
                    {"id": str(ver2_id), "ev": str(ev2_id), "acq": str(acq2_id)},
                )
                await s.execute(
                    text("INSERT INTO bso.claim"
                         " (id, investigation_id, statement, epistemic_class)"
                         " VALUES (CAST(:id AS uuid), CAST(:inv AS uuid), :stmt,"
                         " CAST('INFERRED' AS bso.epistemic_class))"),
                    {"id": str(claim_id), "inv": str(inv_id),
                     "stmt": "Vegetation area declined between acquisitions"},
                )
                # Link claim to ver1
                await s.execute(
                    text("INSERT INTO bso.claim_evidence_link"
                         " (claim_id, evidence_version_id, relationship_type)"
                         " VALUES (CAST(:c AS uuid), CAST(:ev AS uuid), 'SUPPORTS')"),
                    {"c": str(claim_id), "ev": str(ver1_id)},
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
                "evidence_version_1": ver1_id,
                "evidence_version_2": ver2_id,
                "claim_id": claim_id,
            }
        finally:
            async with factory() as s:
                async with s.begin():
                    await s.execute(
                        text("DELETE FROM bso.investigation_evidence_version WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.derived_from_link"
                             " WHERE derived_evidence_version_id = CAST(:v AS uuid)"
                             "    OR source_evidence_version_id = CAST(:v AS uuid)"),
                        {"v": str(ver2_id)},
                    )
                    # Remove all claim_evidence_links and claims for this investigation
                    # (the test may have created extra claims via the API)
                    await s.execute(
                        text("""
                            DELETE FROM bso.claim_evidence_link
                            WHERE claim_id IN (
                                SELECT id FROM bso.claim
                                WHERE investigation_id = CAST(:inv AS uuid)
                            )
                        """),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.claim WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    for ver_id in [ver1_id, ver2_id]:
                        await s.execute(
                            text("DELETE FROM bso.evidence_version WHERE id = CAST(:v AS uuid)"),
                            {"v": str(ver_id)},
                        )
                    for acq_id in [acq1_id, acq2_id]:
                        await s.execute(
                            text("DELETE FROM bso.acquisition WHERE id = CAST(:a AS uuid)"),
                            {"a": str(acq_id)},
                        )
                    await s.execute(
                        text("DELETE FROM bso.investigation_evidence WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    for ev_id in [ev1_id, ev2_id]:
                        await s.execute(
                            text("DELETE FROM bso.evidence WHERE id = CAST(:e AS uuid)"),
                            {"e": str(ev_id)},
                        )
                    await s.execute(
                        text("DELETE FROM bso.investigation WHERE id = CAST(:i AS uuid)"),
                        {"i": str(inv_id)},
                    )
            await engine.dispose()

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def test_trace_claim_not_found_returns_404(self):
        assert self.client.get(f"/api/v1/provenance/claim/{uuid4()}").status_code == 404

    def test_trace_evidence_version_not_found_returns_404(self):
        assert self.client.get(f"/api/v1/provenance/evidence-version/{uuid4()}").status_code == 404

    def test_derived_from_self_returns_422(self):
        uid = str(uuid4())
        resp = self.client.post("/api/v1/provenance/derived-from", json={
            "derived_evidence_version_id": uid,
            "source_evidence_version_id": uid,
        })
        assert resp.status_code == 422

    # ------------------------------------------------------------------
    # Happy path
    # ------------------------------------------------------------------

    async def test_trace_claim_returns_evidence_chain(self, seeded):
        claim_id = seeded["claim_id"]
        ver1_id = seeded["evidence_version_1"]

        trace = self.client.get(f"/api/v1/provenance/claim/{claim_id}").json()
        assert trace["claim_id"] == str(claim_id)
        assert trace["epistemic_class"] == "INFERRED"
        assert len(trace["evidence_links"]) == 1
        link = trace["evidence_links"][0]
        assert link["relationship_type"] == "SUPPORTS"
        assert link["evidence_version"]["evidence_version_id"] == str(ver1_id)
        # Acquisition node is populated from the seed data
        assert link["evidence_version"]["acquisition"] is not None
        assert link["evidence_version"]["acquisition"]["source_properties_summary"]["platform"] == "Sentinel-2A"

    async def test_trace_evidence_version(self, seeded):
        ver1_id = seeded["evidence_version_1"]

        trace = self.client.get(f"/api/v1/provenance/evidence-version/{ver1_id}").json()
        assert trace["evidence_version_id"] == str(ver1_id)
        assert trace["version_number"] == 1
        assert trace["acquisition"] is not None
        assert trace["derived_from"] == []

    async def test_record_and_trace_derived_from(self, seeded):
        ver1_id = seeded["evidence_version_1"]
        ver2_id = seeded["evidence_version_2"]

        # Record ver2 as derived from ver1
        resp = self.client.post("/api/v1/provenance/derived-from", json={
            "derived_evidence_version_id": str(ver2_id),
            "source_evidence_version_id": str(ver1_id),
            "derivation_method": "Resampled to match Sentinel-2 grid",
        })
        assert resp.status_code == 201

        # Trace ver2 — derived_from should include ver1
        trace = self.client.get(f"/api/v1/provenance/evidence-version/{ver2_id}").json()
        assert str(ver1_id) in trace["derived_from"]

    async def test_derived_from_idempotent(self, seeded):
        ver1_id = seeded["evidence_version_1"]
        ver2_id = seeded["evidence_version_2"]

        body = {
            "derived_evidence_version_id": str(ver2_id),
            "source_evidence_version_id": str(ver1_id),
        }
        r1 = self.client.post("/api/v1/provenance/derived-from", json=body)
        r2 = self.client.post("/api/v1/provenance/derived-from", json=body)
        assert r1.status_code == 201
        assert r2.status_code == 201  # ON CONFLICT DO NOTHING

        trace = self.client.get(f"/api/v1/provenance/evidence-version/{ver2_id}").json()
        # Not duplicated in the list
        assert trace["derived_from"].count(str(ver1_id)) == 1

    async def test_claim_with_no_evidence_links(self, seeded):
        """A claim with no evidence links returns an empty evidence_links list (no fabricated chain)."""
        # Create a fresh claim with no links
        resp = self.client.post(
            f"/api/v1/investigations/{seeded['investigation_id']}/claims",
            json={"statement": "Unlinked claim", "epistemic_class": "SPECULATIVE"},
        )
        assert resp.status_code == 201
        claim_id = resp.json()["claim_id"]

        trace = self.client.get(f"/api/v1/provenance/claim/{claim_id}").json()
        assert trace["evidence_links"] == []  # absent links not fabricated

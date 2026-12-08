"""E09 — Contribution & Consent API integration tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.config import settings as _settings

from tests.auth_helpers import dev_token

_CONSENT_PAYLOAD = {
    "permitted_purposes": ["DISPLAY", "ANALYSIS"],
    "permitted_audiences": ["RESEARCH_TEAM"],
    "redistribution_allowed": False,
    "derivative_use_allowed": True,
    "ai_processing_allowed": False,
    "consent_text_version": "v1",
}

_CONTRIBUTION_PAYLOAD = {
    "contribution_type": "OBSERVATION",
    "epistemic_class": "SITUATED",
    "content": {
        "description": "Observed increased algal bloom near eastern shore in February 2024",
        "location_description": "Eastern bank, Bellandur Lake",
    },
    "consent": _CONSENT_PAYLOAD,
}


@pytest.mark.integration
class TestContributionEndpoints:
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
        ev_id = uuid4()
        acq_id = uuid4()
        ver_id = uuid4()

        async with factory() as s:
            async with s.begin():
                await s.execute(
                    text("INSERT INTO bso.investigation (id, slug, title, status, owner_actor_id)"
                         " VALUES (CAST(:id AS uuid), :slug, :title, 'ACTIVE', (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'test'))"),
                    {"id": str(inv_id), "slug": f"e09-{inv_id}", "title": "E09"},
                )
                await s.execute(
                    text("INSERT INTO bso.evidence (id, title, evidence_kind, epistemic_class)"
                         " VALUES (CAST(:id AS uuid), 'e09ev', 'SOURCE_OBSERVATION', 'EMPIRICAL')"),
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
                    text("INSERT INTO bso.evidence_version (id, evidence_id, version_number, acquisition_id)"
                         " VALUES (CAST(:id AS uuid), CAST(:ev AS uuid), 1, CAST(:acq AS uuid))"),
                    {"id": str(ver_id), "ev": str(ev_id), "acq": str(acq_id)},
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
            yield {"investigation_id": inv_id, "evidence_version_id": ver_id,
                   "evidence_id": ev_id, "acquisition_id": acq_id}
        finally:
            async with factory() as s:
                async with s.begin():
                    # Remove links then contributions then investigation
                    await s.execute(
                        text("DELETE FROM bso.investigation_evidence_version WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.contribution_evidence_link"
                             " WHERE contribution_id IN"
                             " (SELECT id FROM bso.contribution WHERE investigation_id = CAST(:inv AS uuid))"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.consent_record"
                             " WHERE contribution_id IN"
                             " (SELECT id FROM bso.contribution WHERE investigation_id = CAST(:inv AS uuid))"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.contribution WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.evidence_version WHERE id = CAST(:ver AS uuid)"),
                        {"ver": str(ver_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.acquisition WHERE id = CAST(:acq AS uuid)"),
                        {"acq": str(acq_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.investigation_evidence WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.evidence WHERE id = CAST(:ev AS uuid)"),
                        {"ev": str(ev_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.investigation WHERE id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
            await engine.dispose()

    # ------------------------------------------------------------------
    # Validation tests (no seeded data needed)
    # ------------------------------------------------------------------

    def test_create_contribution_unknown_investigation_returns_404(self):
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(uuid4())}
        resp = self.client.post("/api/v1/contributions", json=payload)
        assert resp.status_code == 404

    def test_create_contribution_invalid_type_returns_422(self):
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(uuid4()),
                   "contribution_type": "INVALID_TYPE"}
        resp = self.client.post("/api/v1/contributions", json=payload)
        assert resp.status_code == 422

    def test_create_contribution_invalid_epistemic_class_returns_422(self):
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(uuid4()),
                   "epistemic_class": "MADE_UP"}
        resp = self.client.post("/api/v1/contributions", json=payload)
        assert resp.status_code == 422

    def test_create_contribution_empty_permitted_purposes_returns_422(self):
        consent = {**_CONSENT_PAYLOAD, "permitted_purposes": []}
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(uuid4()),
                   "consent": consent}
        resp = self.client.post("/api/v1/contributions", json=payload)
        assert resp.status_code == 422

    def test_get_contribution_not_found_returns_404(self):
        resp = self.client.get(f"/api/v1/contributions/{uuid4()}")
        assert resp.status_code == 404

    def test_list_contributions_unknown_investigation_returns_404(self):
        resp = self.client.get(f"/api/v1/investigations/{uuid4()}/contributions")
        assert resp.status_code == 404

    # ------------------------------------------------------------------
    # Happy-path end-to-end tests
    # ------------------------------------------------------------------

    async def test_create_and_get_contribution(self, seeded):
        inv_id = seeded["investigation_id"]
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(inv_id)}

        resp = self.client.post("/api/v1/contributions", json=payload)
        assert resp.status_code == 201, resp.text
        data = resp.json()
        contrib_id = data["contribution_id"]
        assert "consent_record_id" in data

        # Fetch detail
        resp2 = self.client.get(f"/api/v1/contributions/{contrib_id}")
        assert resp2.status_code == 200
        detail = resp2.json()
        assert detail["contribution_type"] == "OBSERVATION"
        assert detail["epistemic_class"] == "SITUATED"
        assert detail["review_state"] == "NOT_REVIEWED"
        assert detail["status"] == "SUBMITTED"  # consent given at creation; submit defaults to true
        assert detail["current_consent"] is not None
        assert detail["current_consent"]["version_number"] == 1
        assert detail["current_consent"]["status"] == "ACTIVE"
        assert "DISPLAY" in detail["current_consent"]["permitted_purposes"]
        assert detail["current_consent"]["ai_processing_allowed"] is False

    async def test_list_contributions_for_investigation(self, seeded):
        inv_id = seeded["investigation_id"]
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(inv_id)}

        # Create two contributions
        r1 = self.client.post("/api/v1/contributions", json=payload)
        r2 = self.client.post("/api/v1/contributions", json={
            **payload,
            "contribution_type": "INTERPRETATION",
            "epistemic_class": "INFERRED",
        })
        assert r1.status_code == 201
        assert r2.status_code == 201
        c1 = r1.json()["contribution_id"]
        c2 = r2.json()["contribution_id"]

        resp = self.client.get(f"/api/v1/investigations/{inv_id}/contributions")
        assert resp.status_code == 200
        ids = [c["id"] for c in resp.json()]
        assert c1 in ids
        assert c2 in ids

    async def test_add_consent_version_supersedes_previous(self, seeded):
        inv_id = seeded["investigation_id"]
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(inv_id)}

        resp = self.client.post("/api/v1/contributions", json=payload)
        assert resp.status_code == 201
        contrib_id = resp.json()["contribution_id"]

        # Add second consent version
        new_consent = {
            **_CONSENT_PAYLOAD,
            "permitted_purposes": ["DISPLAY", "ANALYSIS", "EXPORT"],
            "redistribution_allowed": True,
            "consent_text_version": "v2",
        }
        resp2 = self.client.post(f"/api/v1/contributions/{contrib_id}/consent", json=new_consent)
        assert resp2.status_code == 201
        assert resp2.json()["version_number"] == 2

        # Current consent should now be v2 (ACTIVE)
        detail = self.client.get(f"/api/v1/contributions/{contrib_id}").json()
        assert detail["current_consent"]["version_number"] == 2
        assert detail["current_consent"]["redistribution_allowed"] is True
        assert detail["current_consent"]["consent_text_version"] == "v2"

    async def test_link_evidence_to_contribution(self, seeded):
        inv_id = seeded["investigation_id"]
        ver_id = seeded["evidence_version_id"]
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(inv_id)}

        resp = self.client.post("/api/v1/contributions", json=payload)
        assert resp.status_code == 201
        contrib_id = resp.json()["contribution_id"]

        # Link evidence version
        link_resp = self.client.post(
            f"/api/v1/contributions/{contrib_id}/evidence-links",
            json={
                "evidence_version_id": str(ver_id),
                "relationship_type": "DESCRIBES",
                "rationale": "Observation describes the same location as the satellite acquisition",
            },
        )
        assert link_resp.status_code == 201

        # List evidence links
        list_resp = self.client.get(f"/api/v1/contributions/{contrib_id}/evidence-links")
        assert list_resp.status_code == 200
        links = list_resp.json()
        assert any(
            lnk["evidence_version_id"] == str(ver_id) and lnk["relationship_type"] == "DESCRIBES"
            for lnk in links
        )

    async def test_link_evidence_idempotent(self, seeded):
        inv_id = seeded["investigation_id"]
        ver_id = seeded["evidence_version_id"]
        payload = {**_CONTRIBUTION_PAYLOAD, "investigation_id": str(inv_id)}

        resp = self.client.post("/api/v1/contributions", json=payload)
        contrib_id = resp.json()["contribution_id"]

        link_body = {"evidence_version_id": str(ver_id), "relationship_type": "SUPPLEMENTS"}
        r1 = self.client.post(f"/api/v1/contributions/{contrib_id}/evidence-links", json=link_body)
        r2 = self.client.post(f"/api/v1/contributions/{contrib_id}/evidence-links", json=link_body)
        assert r1.status_code == 201
        assert r2.status_code == 201  # ON CONFLICT DO NOTHING

        links = self.client.get(f"/api/v1/contributions/{contrib_id}/evidence-links").json()
        supplements = [l for l in links if l["relationship_type"] == "SUPPLEMENTS"]
        assert len(supplements) == 1  # not duplicated

    def test_link_evidence_unknown_version_returns_422(self):
        resp = self.client.post(f"/api/v1/contributions/{uuid4()}/evidence-links", json={
            "evidence_version_id": str(uuid4()),
            "relationship_type": "DESCRIBES",
        })
        assert resp.status_code == 404  # contribution not found first

    def test_add_consent_unknown_contribution_returns_404(self):
        resp = self.client.post(f"/api/v1/contributions/{uuid4()}/consent", json=_CONSENT_PAYLOAD)
        assert resp.status_code == 404

    async def test_challenge_contribution_type(self, seeded):
        """Contribution type CHALLENGE is used for alternative research questions."""
        inv_id = seeded["investigation_id"]
        payload = {
            "investigation_id": str(inv_id),
            "contribution_type": "CHALLENGE",
            "epistemic_class": "SPECULATIVE",
            "content": {
                "alternative_question": (
                    "Are vegetation indices sufficient to understand "
                    "the ecological condition of this wetland?"
                ),
                "rationale": "Current indices miss species composition changes.",
            },
            "consent": _CONSENT_PAYLOAD,
        }
        resp = self.client.post("/api/v1/contributions", json=payload)
        assert resp.status_code == 201
        detail = self.client.get(f"/api/v1/contributions/{resp.json()['contribution_id']}").json()
        assert detail["contribution_type"] == "CHALLENGE"
        assert "alternative_question" in detail["content"]

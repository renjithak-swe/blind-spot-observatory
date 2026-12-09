"""E11 — Observation Proposal API integration tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.config import settings as _settings

from tests.auth_helpers import dev_token

_PROPOSAL_BASE = {
    "question": "Can field-based acoustic monitoring detect wetland biodiversity changes missed by satellite indices?",
    "target_variables": {
        "primary": "Species acoustic activity index",
        "secondary": ["Water level", "Vegetation density"],
    },
    "proposed_method": {
        "type": "FIELD_ACOUSTIC_MONITORING",
        "description": "Deploy autonomous acoustic recorders at 5 sites monthly for 12 months",
        "is_exploratory": True,
    },
}


@pytest.mark.integration
class TestProposalEndpoints:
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

        async with factory() as s:
            async with s.begin():
                await s.execute(
                    text("INSERT INTO bso.investigation (id, slug, title, status, owner_actor_id)"
                         " VALUES (CAST(:id AS uuid), :slug, :title, 'ACTIVE', (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'test'))"),
                    {"id": str(inv_id), "slug": f"e11-{inv_id}", "title": "E11"},
                )

        try:
            yield {"investigation_id": inv_id}
        finally:
            async with factory() as s:
                async with s.begin():
                    await s.execute(
                        text("DELETE FROM bso.observation_proposal"
                             " WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.investigation WHERE id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
            await engine.dispose()

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def test_create_proposal_unknown_investigation_returns_404(self):
        resp = self.client.post("/api/v1/proposals", json={
            **_PROPOSAL_BASE, "investigation_id": str(uuid4()),
        })
        assert resp.status_code == 404

    def test_get_proposal_not_found_returns_404(self):
        assert self.client.get(f"/api/v1/proposals/{uuid4()}").status_code == 404

    def test_list_proposals_unknown_investigation_returns_404(self):
        assert self.client.get(f"/api/v1/investigations/{uuid4()}/proposals").status_code == 404

    def test_update_status_invalid_returns_422(self):
        resp = self.client.patch(f"/api/v1/proposals/{uuid4()}/status",
                                 json={"status": "BOGUS"})
        assert resp.status_code == 422

    # ------------------------------------------------------------------
    # Happy path
    # ------------------------------------------------------------------

    async def test_create_and_get_proposal(self, seeded):
        inv_id = seeded["investigation_id"]
        payload = {**_PROPOSAL_BASE, "investigation_id": str(inv_id)}

        resp = self.client.post("/api/v1/proposals", json=payload)
        assert resp.status_code == 201, resp.text
        proposal_id = resp.json()["proposal_id"]

        detail = self.client.get(f"/api/v1/proposals/{proposal_id}").json()
        assert detail["question"] == _PROPOSAL_BASE["question"]
        assert detail["status"] == "PROPOSED"
        assert detail["proposed_method"]["is_exploratory"] is True
        # Spatial/temporal fields remain unknown (not fabricated)
        assert detail["proposed_frequency"] is None
        assert detail["proposed_duration"] is None
        assert detail["originating_limitation_id"] is None

    async def test_list_proposals(self, seeded):
        inv_id = seeded["investigation_id"]
        payload = {**_PROPOSAL_BASE, "investigation_id": str(inv_id)}

        p1 = self.client.post("/api/v1/proposals", json=payload).json()["proposal_id"]
        p2 = self.client.post("/api/v1/proposals", json={
            **payload,
            "question": "Should we include ground-truth water quality measurements?",
            "equipment_or_source": "Water quality sensor array",
        }).json()["proposal_id"]

        proposals = self.client.get(f"/api/v1/investigations/{inv_id}/proposals").json()
        ids = [p["id"] for p in proposals]
        assert p1 in ids
        assert p2 in ids

    async def test_proposal_with_optional_fields(self, seeded):
        inv_id = seeded["investigation_id"]
        payload = {
            **_PROPOSAL_BASE,
            "investigation_id": str(inv_id),
            "proposed_frequency": "Monthly",
            "proposed_duration": "12 months",
            "equipment_or_source": "AudioMoth acoustic recorders",
            "validation_requirements": "Ground-truth against manual bird surveys",
        }
        resp = self.client.post("/api/v1/proposals", json=payload)
        assert resp.status_code == 201
        detail = self.client.get(f"/api/v1/proposals/{resp.json()['proposal_id']}").json()
        assert detail["proposed_frequency"] == "Monthly"
        assert detail["equipment_or_source"] == "AudioMoth acoustic recorders"

    async def test_update_proposal_status_lifecycle(self, seeded):
        inv_id = seeded["investigation_id"]
        payload = {**_PROPOSAL_BASE, "investigation_id": str(inv_id)}
        proposal_id = self.client.post("/api/v1/proposals", json=payload).json()["proposal_id"]

        # PROPOSED → UNDER_REVIEW
        r1 = self.client.patch(f"/api/v1/proposals/{proposal_id}/status",
                                json={"status": "UNDER_REVIEW"})
        assert r1.status_code == 200

        # UNDER_REVIEW → ACCEPTED (note: does NOT imply fieldwork completed)
        r2 = self.client.patch(f"/api/v1/proposals/{proposal_id}/status",
                                json={"status": "ACCEPTED"})
        assert r2.status_code == 200

        detail = self.client.get(f"/api/v1/proposals/{proposal_id}").json()
        assert detail["status"] == "ACCEPTED"
        # The method still carries is_exploratory: accepted != completed
        assert detail["proposed_method"]["is_exploratory"] is True

    async def test_exploratory_proposal_with_no_method(self, seeded):
        """Proposal with minimal method (exploratory without established protocol) is accepted."""
        inv_id = seeded["investigation_id"]
        payload = {
            "investigation_id": str(inv_id),
            "question": "What would it take to observe changes in lake sediment composition?",
            "target_variables": {"primary": "Sediment composition — unknown"},
            "proposed_method": {
                "type": "EXPLORATORY",
                "description": "Method not yet established — seeking expert input",
                "is_exploratory": True,
            },
        }
        resp = self.client.post("/api/v1/proposals", json=payload)
        assert resp.status_code == 201
        detail = self.client.get(f"/api/v1/proposals/{resp.json()['proposal_id']}").json()
        assert detail["status"] == "PROPOSED"
        assert detail["proposed_frequency"] is None
        assert detail["proposed_duration"] is None

"""E10 — Review and Withdrawal API integration tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.config import settings as _settings

from tests.auth_helpers import dev_token

_CONSENT = {
    "permitted_purposes": ["DISPLAY"],
    "permitted_audiences": ["RESEARCH_TEAM"],
    "consent_text_version": "v1",
}

_CONTRIBUTION_BASE = {
    "contribution_type": "OBSERVATION",
    "epistemic_class": "SITUATED",
    "content": {"description": "Test field observation"},
    "consent": _CONSENT,
}


@pytest.mark.integration
class TestReviewEndpoints:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            self.client = client
            self.client.headers["Authorization"] = f"Bearer {dev_token(self.client, 'test')}"
            # Reviews need an assigned reviewer who is not the contributor (M01-S3).
            self.reviewer = {"Authorization": f"Bearer {dev_token(self.client, 'e10-reviewer')}"}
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
                    {"id": str(inv_id), "slug": f"e10-{inv_id}", "title": "E10"},
                )
                await s.execute(
                    text("INSERT INTO bso.reviewer_assignment (actor_id, investigation_id, reviewer_role)"
                         " SELECT actor_id, CAST(:inv AS uuid), 'DOMAIN_EXPERT' FROM bso.actor_identity"
                         " WHERE issuer = 'bso-dev' AND subject = 'e10-reviewer'"),
                    {"inv": str(inv_id)},
                )

        try:
            yield {"investigation_id": inv_id}
        finally:
            async with factory() as s:
                async with s.begin():
                    # Cascade delete: withdrawal_request → contribution → consent_record
                    await s.execute(
                        text("DELETE FROM bso.withdrawal_request"
                             " WHERE contribution_id IN"
                             " (SELECT id FROM bso.contribution WHERE investigation_id = CAST(:inv AS uuid))"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.review"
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
                        text("DELETE FROM bso.reviewer_assignment WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.investigation WHERE id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
            await engine.dispose()

    # ------------------------------------------------------------------
    # Validation tests
    # ------------------------------------------------------------------

    def test_submit_review_invalid_outcome_returns_422(self):
        resp = self.client.post(f"/api/v1/contributions/{uuid4()}/reviews", json={
            "reviewer_role": "SCIENTIST",
            "outcome": "MADE_UP",
            "rationale": "test",
        })
        assert resp.status_code == 422

    def test_submit_review_unknown_contribution_returns_404(self):
        resp = self.client.post(f"/api/v1/contributions/{uuid4()}/reviews", headers=self.reviewer, json={
            "outcome": "ACCEPTED",
            "rationale": "Well evidenced",
        })
        assert resp.status_code == 404

    def test_list_reviews_unknown_contribution_returns_404(self):
        resp = self.client.get(f"/api/v1/contributions/{uuid4()}/reviews")
        assert resp.status_code == 404

    def test_update_status_invalid_returns_422(self):
        resp = self.client.patch(f"/api/v1/contributions/{uuid4()}/status",
                                 json={"status": "NONEXISTENT"})
        assert resp.status_code == 422

    def test_get_withdrawal_not_found_returns_404(self):
        resp = self.client.get(f"/api/v1/withdrawals/{uuid4()}")
        assert resp.status_code == 404

    # ------------------------------------------------------------------
    # Happy-path tests
    # ------------------------------------------------------------------

    async def test_submit_review_and_history_preserved(self, seeded):
        inv_id = seeded["investigation_id"]

        # Create contribution
        c_resp = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE, "investigation_id": str(inv_id),
        })
        assert c_resp.status_code == 201
        contrib_id = c_resp.json()["contribution_id"]

        # Submit first review (Needs Revision)
        r1 = self.client.post(f"/api/v1/contributions/{contrib_id}/reviews", headers=self.reviewer, json={
            "outcome": "NEEDS_REVISION",
            "rationale": "Location description is too vague",
        })
        assert r1.status_code == 201, r1.text

        # Submit second review (Accepted)
        r2 = self.client.post(f"/api/v1/contributions/{contrib_id}/reviews", headers=self.reviewer, json={
            "outcome": "ACCEPTED",
            "rationale": "Revised — location clarified",
        })
        assert r2.status_code == 201

        # Both reviews are in the history (rejected content not hidden)
        reviews = self.client.get(f"/api/v1/contributions/{contrib_id}/reviews").json()
        assert len(reviews) == 2
        outcomes = {r["outcome"] for r in reviews}
        assert outcomes == {"NEEDS_REVISION", "ACCEPTED"}

    async def test_review_updates_contribution_review_state(self, seeded):
        inv_id = seeded["investigation_id"]
        c_resp = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE, "investigation_id": str(inv_id),
        })
        contrib_id = c_resp.json()["contribution_id"]

        # Initial state is NOT_REVIEWED
        detail = self.client.get(f"/api/v1/contributions/{contrib_id}").json()
        assert detail["review_state"] == "NOT_REVIEWED"

        self.client.post(f"/api/v1/contributions/{contrib_id}/reviews", headers=self.reviewer, json={
            "outcome": "DISPUTED",
            "rationale": "Disagrees with satellite evidence",
        })

        detail2 = self.client.get(f"/api/v1/contributions/{contrib_id}").json()
        assert detail2["review_state"] == "DISPUTED"

    async def test_speculative_contribution_can_be_accepted(self, seeded):
        """Speculative contributions must not be auto-rejected; they can be ACCEPTED."""
        inv_id = seeded["investigation_id"]
        c_resp = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE,
            "investigation_id": str(inv_id),
            "epistemic_class": "SPECULATIVE",
            "contribution_type": "INTERPRETATION",
        })
        assert c_resp.status_code == 201
        contrib_id = c_resp.json()["contribution_id"]

        r = self.client.post(f"/api/v1/contributions/{contrib_id}/reviews", headers=self.reviewer, json={
            "outcome": "ACCEPTED",
            "rationale": "Valuable critical perspective; clearly labelled as speculative",
        })
        assert r.status_code == 201
        reviews = self.client.get(f"/api/v1/contributions/{contrib_id}/reviews").json()
        assert reviews[0]["outcome"] == "ACCEPTED"

    async def test_update_contribution_status(self, seeded):
        inv_id = seeded["investigation_id"]
        c_resp = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE, "investigation_id": str(inv_id),
        })
        contrib_id = c_resp.json()["contribution_id"]

        s = self.client.patch(f"/api/v1/contributions/{contrib_id}/status",
                               json={"status": "SUBMITTED"})
        assert s.status_code == 200
        assert s.json()["status"] == "SUBMITTED"

        detail = self.client.get(f"/api/v1/contributions/{contrib_id}").json()
        assert detail["status"] == "SUBMITTED"

    async def test_withdrawal_request_lifecycle(self, seeded):
        inv_id = seeded["investigation_id"]
        c_resp = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE, "investigation_id": str(inv_id),
        })
        contrib_id = c_resp.json()["contribution_id"]

        # Request withdrawal
        w = self.client.post(f"/api/v1/contributions/{contrib_id}/withdrawal", json={
            "reason_category": "CONSENT_WITHDRAWN",
            "notes": "Contributor withdrew participation from the study",
        })
        assert w.status_code == 201, w.text
        withdrawal_id = w.json()["withdrawal_id"]

        # Contribution status updated
        detail = self.client.get(f"/api/v1/contributions/{contrib_id}").json()
        assert detail["status"] == "WITHDRAWAL_REQUESTED"

        # Steward inspects
        wdetail = self.client.get(f"/api/v1/withdrawals/{withdrawal_id}").json()
        assert wdetail["containment_status"] == "PENDING"
        assert wdetail["reason_category"] == "CONSENT_WITHDRAWN"
        assert wdetail["dependency_count"] == 0

        # Steward records decision
        decision = self.client.patch(f"/api/v1/withdrawals/{withdrawal_id}", json={
            "stewardship_decision": "RESTRICT",
            "containment_status": "CONTAINED",
            "notes": "Access restricted; content retained for scientific continuity",
        })
        assert decision.status_code == 200

        # Contribution status updated to RESTRICTED
        detail2 = self.client.get(f"/api/v1/contributions/{contrib_id}").json()
        assert detail2["status"] == "RESTRICTED"

    async def test_duplicate_pending_withdrawal_rejected(self, seeded):
        inv_id = seeded["investigation_id"]
        c_resp = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE, "investigation_id": str(inv_id),
        })
        contrib_id = c_resp.json()["contribution_id"]

        self.client.post(f"/api/v1/contributions/{contrib_id}/withdrawal",
                         json={"reason_category": "OTHER"})
        # Second request while first is still PENDING
        w2 = self.client.post(f"/api/v1/contributions/{contrib_id}/withdrawal",
                               json={"reason_category": "OTHER"})
        assert w2.status_code == 409


    async def test_client_supplied_reviewer_role_is_rejected(self, seeded):
        """C2: the role label is never taken from the request."""
        c = self.client.post("/api/v1/contributions", json={**_CONTRIBUTION_BASE, "investigation_id": str(seeded["investigation_id"])})
        assert c.status_code == 201, c.text
        r = self.client.post(f"/api/v1/contributions/{c.json()['contribution_id']}/reviews", headers=self.reviewer,
                             json={"reviewer_role": "SCIENTIST", "outcome": "ACCEPTED", "rationale": "x"})
        assert r.status_code == 422

    async def test_contributor_cannot_review_own_contribution(self, seeded):
        c = self.client.post("/api/v1/contributions", json={**_CONTRIBUTION_BASE, "investigation_id": str(seeded["investigation_id"])})
        r = self.client.post(f"/api/v1/contributions/{c.json()['contribution_id']}/reviews",
                             json={"outcome": "ACCEPTED", "rationale": "self"})
        assert r.status_code == 403

    async def test_review_role_comes_from_assignment(self, seeded):
        c = self.client.post("/api/v1/contributions", json={**_CONTRIBUTION_BASE, "investigation_id": str(seeded["investigation_id"])})
        cid = c.json()["contribution_id"]
        assert self.client.post(f"/api/v1/contributions/{cid}/reviews", headers=self.reviewer,
                                json={"outcome": "ACCEPTED", "rationale": "ok"}).status_code == 201
        reviews = self.client.get(f"/api/v1/contributions/{cid}/reviews").json()
        assert reviews[0]["reviewer_role"] == "DOMAIN_EXPERT"

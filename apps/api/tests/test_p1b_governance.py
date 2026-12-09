"""P1-B — Governance E2E: withdrawal enforcement + dependency tracking.

Gaps not covered by E10:
- Withdrawn contributions (DELETE decision) must be excluded from the public list.
- REDACT decision (PARTIALLY_WITHDRAWN) must remain visible — content redacted, not erased.
- Governance dependencies must be counted when a steward inspects a withdrawal request.
"""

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
    "content": {"description": "Field observation near Bellandur eastern shore"},
    "consent": _CONSENT,
}


@pytest.mark.integration
class TestGovernanceEnforcement:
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
                    {"id": str(inv_id), "slug": f"p1b-{inv_id}", "title": "P1-B Governance"},
                )

        try:
            yield {"investigation_id": inv_id, "db_factory": factory}
        finally:
            async with factory() as s:
                async with s.begin():
                    await s.execute(
                        text("DELETE FROM bso.governance_dependency"
                             " WHERE source_id IN"
                             " (SELECT id FROM bso.contribution WHERE investigation_id = CAST(:inv AS uuid))"),
                        {"inv": str(inv_id)},
                    )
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
                        text("DELETE FROM bso.investigation WHERE id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
            await engine.dispose()

    # ------------------------------------------------------------------

    async def test_full_delete_withdrawal_excludes_from_list(self, seeded):
        """DELETE decision → WITHDRAWN → contribution absent from public list."""
        inv_id = seeded["investigation_id"]

        c = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE, "investigation_id": str(inv_id),
        })
        assert c.status_code == 201
        contrib_id = c.json()["contribution_id"]

        # Confirm it appears in the list before withdrawal
        before = self.client.get(f"/api/v1/investigations/{inv_id}/contributions").json()
        assert any(r["id"] == contrib_id for r in before)

        # Contributor requests withdrawal
        w = self.client.post(f"/api/v1/contributions/{contrib_id}/withdrawal",
                             json={"reason_category": "CONSENT_WITHDRAWN"})
        assert w.status_code == 201
        withdrawal_id = w.json()["withdrawal_id"]

        # Steward decides: DELETE (full removal)
        d = self.client.patch(f"/api/v1/withdrawals/{withdrawal_id}", json={
            "stewardship_decision": "DELETE",
            "containment_status": "CONTAINED",
        })
        assert d.status_code == 200

        # Contribution status is WITHDRAWN
        detail = self.client.get(f"/api/v1/contributions/{contrib_id}").json()
        assert detail["status"] == "WITHDRAWN"

        # Must NOT appear in the public list
        after = self.client.get(f"/api/v1/investigations/{inv_id}/contributions").json()
        assert not any(r["id"] == contrib_id for r in after)

    async def test_redact_withdrawal_still_visible_as_partially_withdrawn(self, seeded):
        """REDACT decision → PARTIALLY_WITHDRAWN → still appears in list (content redacted, not erased)."""
        inv_id = seeded["investigation_id"]

        c = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE, "investigation_id": str(inv_id),
        })
        assert c.status_code == 201
        contrib_id = c.json()["contribution_id"]

        w = self.client.post(f"/api/v1/contributions/{contrib_id}/withdrawal",
                             json={"reason_category": "PERSONAL_DATA"})
        withdrawal_id = w.json()["withdrawal_id"]

        self.client.patch(f"/api/v1/withdrawals/{withdrawal_id}", json={
            "stewardship_decision": "REDACT",
            "containment_status": "PARTIALLY_CONTAINED",
            "notes": "Personal location details removed; observation category retained",
        })

        detail = self.client.get(f"/api/v1/contributions/{contrib_id}").json()
        assert detail["status"] == "PARTIALLY_WITHDRAWN"

        # Must still appear in the list (retained for scientific continuity)
        listed = self.client.get(f"/api/v1/investigations/{inv_id}/contributions").json()
        match = next((r for r in listed if r["id"] == contrib_id), None)
        assert match is not None
        assert match["status"] == "PARTIALLY_WITHDRAWN"

    async def test_governance_dependency_counted_in_withdrawal_detail(self, seeded):
        """Downstream dependencies (e.g. a derived COG) are counted when a steward reviews withdrawal."""
        inv_id = seeded["investigation_id"]
        factory = seeded["db_factory"]

        c = self.client.post("/api/v1/contributions", json={
            **_CONTRIBUTION_BASE, "investigation_id": str(inv_id),
        })
        assert c.status_code == 201
        contrib_id = c.json()["contribution_id"]

        # Seed a governance dependency (e.g. a processing manifest derived from this contribution)
        from sqlalchemy import text as _text
        async with factory() as s:
            async with s.begin():
                await s.execute(
                    _text("""
                        INSERT INTO bso.governance_dependency
                            (source_type, source_id, dependent_type, dependent_id, dependency_type)
                        VALUES (
                            'contribution', CAST(:src AS uuid),
                            'processing_manifest', CAST(:dep AS uuid),
                            'DERIVED_FROM_RESTRICTED_SOURCE'
                        )
                    """),
                    {"src": contrib_id, "dep": str(uuid4())},
                )

        w = self.client.post(f"/api/v1/contributions/{contrib_id}/withdrawal",
                             json={"reason_category": "SAFETY_CONCERN"})
        assert w.status_code == 201
        withdrawal_id = w.json()["withdrawal_id"]

        wdetail = self.client.get(f"/api/v1/withdrawals/{withdrawal_id}").json()
        assert wdetail["dependency_count"] == 1
        assert wdetail["containment_status"] == "PENDING"

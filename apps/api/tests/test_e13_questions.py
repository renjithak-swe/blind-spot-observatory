"""E13 — Alternative Research Questions API integration tests."""

from __future__ import annotations

import json
from uuid import uuid4

import pytest
from bso.config import settings as _settings


@pytest.mark.integration
class TestQuestionsEndpoint:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from fastapi.testclient import TestClient
        from bso.main import app
        with TestClient(app) as client:
            self.client = client
            from bso.auth import create_token
            self.client.headers["Authorization"] = f"Bearer {create_token('test', 'STEWARD')}"
            yield

    @pytest.fixture
    async def seeded(self):
        from sqlalchemy.pool import NullPool
        from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
        from sqlalchemy import text

        engine = create_async_engine(
            _settings.database_url,
            poolclass=NullPool,
        )
        factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

        inv_id = uuid4()
        q1_id, q2_id = uuid4(), uuid4()
        contrib_id = uuid4()
        withdrawn_id = uuid4()

        async with factory() as s:
            async with s.begin():
                await s.execute(
                    text("INSERT INTO bso.investigation (id, slug, title, status)"
                         " VALUES (CAST(:id AS uuid), :slug, :title, 'ACTIVE')"),
                    {"id": str(inv_id), "slug": f"e13-{inv_id}", "title": "E13"},
                )
                for vn, (qid, qtext) in enumerate(
                    [(q1_id, "What drove the NDVI decline?"), (q2_id, "How did cloud patterns affect results?")],
                    start=1,
                ):
                    await s.execute(
                        text("INSERT INTO bso.investigation_question"
                             " (id, investigation_id, question_text, version_number)"
                             " VALUES (CAST(:id AS uuid), CAST(:inv AS uuid), :q, :vn)"),
                        {"id": str(qid), "inv": str(inv_id), "q": qtext, "vn": vn},
                    )
                # Active CHALLENGE contribution
                await s.execute(
                    text("INSERT INTO bso.contribution"
                         " (id, investigation_id, contribution_type, epistemic_class, content)"
                         " VALUES (CAST(:id AS uuid), CAST(:inv AS uuid),"
                         " 'CHALLENGE', CAST('SPECULATIVE' AS bso.epistemic_class),"
                         " CAST(:content AS jsonb))"),
                    {
                        "id": str(contrib_id),
                        "inv": str(inv_id),
                        "content": json.dumps({
                            "alternative_question": "Could the decline reflect seasonal drying rather than permanent loss?",
                            "rationale": "The analysis window coincides with the dry season.",
                        }),
                    },
                )
                # Withdrawn CHALLENGE — must not appear in results
                await s.execute(
                    text("INSERT INTO bso.contribution"
                         " (id, investigation_id, contribution_type, epistemic_class, content, status)"
                         " VALUES (CAST(:id AS uuid), CAST(:inv AS uuid),"
                         " 'CHALLENGE', CAST('SPECULATIVE' AS bso.epistemic_class),"
                         " CAST(:content AS jsonb), 'WITHDRAWN')"),
                    {
                        "id": str(withdrawn_id),
                        "inv": str(inv_id),
                        "content": json.dumps({
                            "alternative_question": "Retracted question that should be hidden.",
                        }),
                    },
                )

        try:
            yield {"investigation_id": inv_id, "contribution_id": contrib_id, "withdrawn_id": withdrawn_id}
        finally:
            async with factory() as s:
                async with s.begin():
                    await s.execute(
                        text("DELETE FROM bso.contribution WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    await s.execute(
                        text("DELETE FROM bso.investigation_question WHERE investigation_id = CAST(:inv AS uuid)"),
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

    def test_unknown_investigation_returns_404(self):
        assert self.client.get(f"/api/v1/investigations/{uuid4()}/questions").status_code == 404

    # ------------------------------------------------------------------
    # Happy path
    # ------------------------------------------------------------------

    async def test_returns_original_and_alternatives(self, seeded):
        inv_id = seeded["investigation_id"]
        contrib_id = seeded["contribution_id"]

        resp = self.client.get(f"/api/v1/investigations/{inv_id}/questions")
        assert resp.status_code == 200
        body = resp.json()

        assert len(body["original"]) == 2
        assert body["original"][0]["text"] == "What drove the NDVI decline?"
        assert body["original"][1]["text"] == "How did cloud patterns affect results?"

        assert len(body["alternatives"]) == 1
        alt = body["alternatives"][0]
        assert alt["contribution_id"] == str(contrib_id)
        assert "seasonal drying" in alt["alternative_question"]
        assert "dry season" in alt["rationale"]
        assert alt["epistemic_class"] == "SPECULATIVE"
        assert alt["review_state"] == "NOT_REVIEWED"
        assert alt["status"] == "DRAFT"

    async def test_withdrawn_alternative_excluded(self, seeded):
        inv_id = seeded["investigation_id"]
        body = self.client.get(f"/api/v1/investigations/{inv_id}/questions").json()
        contribution_ids = [a["contribution_id"] for a in body["alternatives"]]
        assert str(seeded["withdrawn_id"]) not in contribution_ids

    async def test_investigation_with_no_challenges(self, seeded):
        """Investigation that exists but has no CHALLENGE contributions returns empty alternatives."""
        # Create a fresh investigation with only original questions, no contributions
        resp = self.client.post("/api/v1/investigations", json={
            "slug": f"no-challenges-{uuid4()}",
            "title": "No alternatives",
            "questions": ["Single question with no alternatives"],
        })
        assert resp.status_code == 201
        inv_id = resp.json()["investigation_id"]

        body = self.client.get(f"/api/v1/investigations/{inv_id}/questions").json()
        assert len(body["original"]) == 1
        assert body["alternatives"] == []

    async def test_speculative_alternative_is_shown(self, seeded):
        """SPECULATIVE epistemic_class is not silently filtered — it appears in results."""
        inv_id = seeded["investigation_id"]
        body = self.client.get(f"/api/v1/investigations/{inv_id}/questions").json()
        speculative = [a for a in body["alternatives"] if a["epistemic_class"] == "SPECULATIVE"]
        assert len(speculative) == 1

"""E08 — Full investigation lifecycle integration tests.

These tests cover cross-module linkage and the key scientific invariants
that individual module tests cannot verify in isolation:

  - limitation → proposal linkage (originating_limitation_id preserved)
  - claim epistemic class is independent of review state
  - non-detection ≠ absence: a limitation with OBSERVATION_AVAILABILITY
    category can exist with no linked evidence (absence stays absent)
  - contribution CHALLENGE content is surfaced by the questions endpoint
  - provenance returns empty arrays (not an error) when no evidence is linked
  - a complete investigation (all entity types populated) is list-retrievable
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.config import settings as _settings

from tests.auth_helpers import dev_token

# ---------------------------------------------------------------------------
# Shared fixture — creates one investigation, tears down everything after
# ---------------------------------------------------------------------------

@pytest.mark.integration
class TestInvestigationLifecycle:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            self.client = client
            self.client.headers["Authorization"] = f"Bearer {dev_token(self.client, 'test')}"
            yield

    @pytest.fixture
    async def investigation(self):
        """Seed one investigation and clean up all dependent rows on teardown."""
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
                    text(
                        "INSERT INTO bso.investigation (id, slug, title, status, owner_actor_id)"
                        " VALUES (CAST(:id AS uuid), :slug, :title, 'ACTIVE', (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'test'))"
                    ),
                    {"id": str(inv_id), "slug": f"e08-{inv_id}", "title": "E08 Lifecycle"},
                )
                await s.execute(
                    text(
                        "INSERT INTO bso.investigation_question (investigation_id, question_text, version_number)"
                        " VALUES (CAST(:inv AS uuid), :q, 1)"
                    ),
                    {"inv": str(inv_id), "q": "What can the sensor not see?"},
                )

        try:
            yield str(inv_id)
        finally:
            # Delete in FK-safe order
            async with factory() as s:
                async with s.begin():
                    # Remove FK dependents of contribution before deleting it
                    for sub_tbl in ("bso.withdrawal_request", "bso.review", "bso.consent_record"):
                        await s.execute(
                            text(f"DELETE FROM {sub_tbl} WHERE contribution_id IN"
                                 " (SELECT id FROM bso.contribution WHERE investigation_id = CAST(:inv AS uuid))"),
                            {"inv": str(inv_id)},
                        )
                    # Null out proposal → limitation FK before deleting limitations
                    await s.execute(
                        text("UPDATE bso.observation_proposal SET originating_limitation_id = NULL"
                             " WHERE investigation_id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
                    for tbl in (
                        "bso.observation_proposal",
                        "bso.contribution",
                        "bso.claim",
                        "bso.limitation",
                        "bso.investigation_question",
                    ):
                        await s.execute(
                            text(f"DELETE FROM {tbl} WHERE investigation_id = CAST(:inv AS uuid)"),
                            {"inv": str(inv_id)},
                        )
                    await s.execute(
                        text("DELETE FROM bso.investigation WHERE id = CAST(:inv AS uuid)"),
                        {"inv": str(inv_id)},
                    )
            await engine.dispose()

    # ------------------------------------------------------------------
    # 1. Limitation → proposal linkage
    # ------------------------------------------------------------------

    async def test_proposal_linked_to_limitation(self, investigation):
        """originating_limitation_id is preserved on the created proposal."""
        # Create limitation with investigation FK
        lim = self.client.post("/api/v1/limitations", json={
            "investigation_id": investigation,
            "limitation_type": "Cloud cover during monsoon",
            "category": "OBSERVATION_AVAILABILITY",
            "description": "Persistent cloud cover blocks optical observation June–September.",
            "detectability_assessment": "Not detectable via passive optical sensing.",
        })
        assert lim.status_code == 201, lim.text
        lim_id = lim.json()["limitation_id"]

        # Create proposal linked to that limitation
        prop = self.client.post("/api/v1/proposals", json={
            "investigation_id": investigation,
            "question": "Can SAR fill the monsoon optical gap?",
            "target_variables": {"primary": "floating vegetation extent"},
            "proposed_method": {"type": "SAR", "description": "Sentinel-1 C-band", "is_exploratory": False},
            "originating_limitation_id": lim_id,
        })
        assert prop.status_code == 201, prop.text
        prop_id = prop.json()["proposal_id"]

        # Verify the link is preserved on detail
        detail = self.client.get(f"/api/v1/proposals/{prop_id}").json()
        assert detail["originating_limitation_id"] == lim_id

        # Verify it surfaces in the investigation's proposal list
        proposals = self.client.get(f"/api/v1/investigations/{investigation}/proposals").json()
        linked = [p for p in proposals if p["id"] == prop_id]
        assert len(linked) == 1
        assert linked[0]["originating_limitation_id"] == lim_id

    # ------------------------------------------------------------------
    # 2. Limitation category — OBSERVATION_AVAILABILITY with no evidence
    # ------------------------------------------------------------------

    async def test_limitation_exists_without_evidence(self, investigation):
        """A limitation can record absence of observability with no evidence version linked.
        Non-detection ≠ absence: the limitation itself carries the epistemic record."""
        lim = self.client.post("/api/v1/limitations", json={
            "investigation_id": investigation,
            "limitation_type": "10 m resolution — sub-pixel heterogeneity",
            "category": "DETECTION_CAPABILITY",
            "description": "Mixed pixels at boundary cannot classify vegetation vs water.",
        })
        assert lim.status_code == 201, lim.text
        lim_id = lim.json()["limitation_id"]

        # Retrievable from investigation list with no linked evidence
        limitations = self.client.get(f"/api/v1/investigations/{investigation}/limitations").json()
        ids = [lim["id"] for lim in limitations]
        assert lim_id in ids

    # ------------------------------------------------------------------
    # 3. Epistemic class is independent of review state
    # ------------------------------------------------------------------

    async def test_speculative_claim_review_independent(self, investigation):
        """SPECULATIVE epistemic class does not force any particular review state.
        A SPECULATIVE claim starts NOT_REVIEWED — not auto-rejected."""
        claim = self.client.post(f"/api/v1/investigations/{investigation}/claims", json={
            "statement": "Subsurface methane may be suppressing macrophyte root growth.",
            "epistemic_class": "SPECULATIVE",
            "scope_description": "Hypothesis only — no supporting evidence yet acquired.",
        })
        assert claim.status_code == 201, claim.text
        claim_id = claim.json()["claim_id"]

        claims = self.client.get(f"/api/v1/investigations/{investigation}/claims").json()
        record = next(c for c in claims if c["id"] == claim_id)

        assert record["epistemic_class"] == "SPECULATIVE"
        # Epistemic class and review state are independent — speculative is NOT_REVIEWED, not DISPUTED
        assert record["review_state"] == "NOT_REVIEWED"

    # ------------------------------------------------------------------
    # 4. Contribution CHALLENGE surfaces as alternative question
    # ------------------------------------------------------------------

    async def test_challenge_contribution_surfaces_as_alternative(self, investigation):
        """A CHALLENGE contribution with 'alternative_question' appears in /questions."""
        contrib = self.client.post("/api/v1/contributions", json={
            "investigation_id": investigation,
            "contribution_type": "CHALLENGE",
            "epistemic_class": "INFERRED",
            "content": {
                "alternative_question": "What would a SAR-first methodology reveal about the monsoon window?",
                "rationale": "The original question privileges optical data; SAR-first reframes the blind spot.",
            },
            "consent": {
                "permitted_purposes": ["research"],
                "permitted_audiences": ["public"],
                "ai_processing_allowed": False,
                "redistribution_allowed": True,
                "derivative_use_allowed": False,
            },
        })
        assert contrib.status_code == 201, contrib.text

        questions = self.client.get(f"/api/v1/investigations/{investigation}/questions").json()
        alt_texts = [a["alternative_question"] for a in questions["alternatives"]]
        assert "What would a SAR-first methodology reveal about the monsoon window?" in alt_texts

    # ------------------------------------------------------------------
    # 5. Provenance returns empty arrays (not 404) when no evidence linked
    # ------------------------------------------------------------------

    async def test_provenance_empty_when_no_evidence_linked(self, investigation):
        """Provenance trace on a claim with no evidence links returns empty arrays.
        Absent links ≠ error — unknown lineage stays unknown."""
        claim = self.client.post(f"/api/v1/investigations/{investigation}/claims", json={
            "statement": "Lake surface area decreased 8% between 2015 and 2020.",
            "epistemic_class": "INFERRED",
        })
        assert claim.status_code == 201, claim.text
        claim_id = claim.json()["claim_id"]

        prov = self.client.get(f"/api/v1/provenance/claim/{claim_id}")
        assert prov.status_code == 200, prov.text
        body = prov.json()
        # No evidence linked — arrays are empty, not fabricated
        assert body["evidence_links"] == []

    # ------------------------------------------------------------------
    # 6. Complete investigation is list-retrievable
    # ------------------------------------------------------------------

    async def test_complete_investigation_in_list(self, investigation):
        """An investigation with all entity types populated is returned by the list endpoint."""
        # Populate: limitation, claim, contribution, proposal
        lim = self.client.post("/api/v1/limitations", json={
            "investigation_id": investigation,
            "limitation_type": "Atmospheric correction uncertainty",
            "category": "PROCESSING",
            "description": "Sen2Cor aerosol retrieval error degrades band 8A reflectance.",
        })
        assert lim.status_code == 201
        lim_id = lim.json()["limitation_id"]

        self.client.post(f"/api/v1/investigations/{investigation}/claims", json={
            "statement": "NDVI increase is partly an atmospheric artefact.",
            "epistemic_class": "INFERRED",
        })

        self.client.post("/api/v1/contributions", json={
            "investigation_id": investigation,
            "contribution_type": "NARRATIVE",
            "epistemic_class": "SITUATED",
            "content": {"narrative": "The lake smelled different after the 2022 rains."},
            "consent": {
                "permitted_purposes": ["research"],
                "permitted_audiences": ["research_community"],
                "ai_processing_allowed": False,
                "redistribution_allowed": False,
                "derivative_use_allowed": False,
            },
        })

        self.client.post("/api/v1/proposals", json={
            "investigation_id": investigation,
            "question": "Should we apply BRDF correction before the NDVI comparison?",
            "target_variables": {"primary": "NDVI bias from BRDF"},
            "proposed_method": {"type": "PROCESSING_CHANGE", "description": "Apply BRDF normalisation", "is_exploratory": False},
            "originating_limitation_id": lim_id,
        })

        # Investigation must appear in the global list
        investigations = self.client.get("/api/v1/investigations").json()
        ids = [inv["id"] for inv in investigations]
        assert investigation in ids

        # Detail endpoint returns the investigation
        detail = self.client.get(f"/api/v1/investigations/{investigation}").json()
        assert detail["id"] == investigation
        assert detail["status"] == "ACTIVE"

"""Contribution, Consent and Evidence-link API.

E09-001: POST /api/v1/contributions/              — create contribution + initial consent record
E09-002: GET  /api/v1/investigations/{id}/contributions — list contributions for investigation
E09-003: GET  /api/v1/contributions/{id}          — get contribution with current consent
E09-004: POST /api/v1/contributions/{id}/consent  — add new consent version (supersedes previous)
E09-005: POST /api/v1/contributions/{id}/evidence-links — link evidence version to contribution
E09-006: GET  /api/v1/contributions/{id}/evidence-links — list evidence relationships

SQL note: use CAST(:p AS type); never :p::type (asyncpg positional param conflict).
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bso import policy
from bso.admission import PageDep
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep

log = logging.getLogger(__name__)
router = APIRouter(tags=["contributions"])

_CONTRIBUTION_TYPES = {
    "OBSERVATION", "INTERPRETATION", "CHALLENGE", "PROPOSAL", "NARRATIVE",
}
_EPISTEMIC_CLASSES = {"EMPIRICAL", "INFERRED", "SITUATED", "SPECULATIVE"}
_EVIDENCE_LINK_TYPES = {"DESCRIBES", "CHALLENGES", "SUPPLEMENTS", "CONTEXTUALIZES"}




# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------

class ConsentIn(BaseModel):
    permitted_purposes: list[str]
    permitted_audiences: list[str]
    attribution_policy: str | None = None
    spatial_precision_policy: str | None = None
    redistribution_allowed: bool = False
    derivative_use_allowed: bool = False
    ai_processing_allowed: bool = False
    valid_from: str | None = None
    valid_until: str | None = None
    consent_text_version: str = "v1"

    @field_validator("permitted_purposes")
    @classmethod
    def at_least_one_purpose(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("permitted_purposes must contain at least one entry")
        return v


class CreateContributionRequest(BaseModel):
    investigation_id: UUID
    contribution_type: str
    epistemic_class: str
    content: dict
    consent: ConsentIn
    # Consent is required at creation, so a contribution is SUBMITTED by default; submit=false
    # keeps it a private DRAFT (owner-only). shortcut: no draft -> submitted transition for the
    # owner yet; M08 (citizen drafts) adds it.
    submit: bool = True

    @field_validator("contribution_type")
    @classmethod
    def valid_type(cls, v: str) -> str:
        if v not in _CONTRIBUTION_TYPES:
            raise ValueError(f"contribution_type must be one of {sorted(_CONTRIBUTION_TYPES)}")
        return v

    @field_validator("epistemic_class")
    @classmethod
    def valid_epistemic(cls, v: str) -> str:
        if v not in _EPISTEMIC_CLASSES:
            raise ValueError(f"epistemic_class must be one of {sorted(_EPISTEMIC_CLASSES)}")
        return v


class ConsentSummary(BaseModel):
    id: str
    version_number: int
    status: str
    permitted_purposes: list[str]
    permitted_audiences: list[str]
    attribution_policy: str | None
    spatial_precision_policy: str | None
    redistribution_allowed: bool
    derivative_use_allowed: bool
    ai_processing_allowed: bool
    consent_text_version: str
    created_at: str


class ContributionSummary(BaseModel):
    id: str
    investigation_id: str
    contribution_type: str
    epistemic_class: str
    review_state: str
    status: str
    content: dict
    created_at: str


class ContributionDetail(ContributionSummary):
    current_consent: ConsentSummary | None = None


class AddConsentRequest(BaseModel):
    permitted_purposes: list[str]
    permitted_audiences: list[str]
    attribution_policy: str | None = None
    spatial_precision_policy: str | None = None
    redistribution_allowed: bool = False
    derivative_use_allowed: bool = False
    ai_processing_allowed: bool = False
    valid_from: str | None = None
    valid_until: str | None = None
    consent_text_version: str = "v1"

    @field_validator("permitted_purposes")
    @classmethod
    def at_least_one_purpose(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("permitted_purposes must contain at least one entry")
        return v


class LinkEvidenceRequest(BaseModel):
    evidence_version_id: UUID
    relationship_type: str
    rationale: str | None = None

    @field_validator("relationship_type")
    @classmethod
    def valid_rel_type(cls, v: str) -> str:
        if v not in _EVIDENCE_LINK_TYPES:
            raise ValueError(f"relationship_type must be one of {sorted(_EVIDENCE_LINK_TYPES)}")
        return v


class EvidenceLinkSummary(BaseModel):
    evidence_version_id: str
    relationship_type: str
    rationale: str | None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _require_draft(db: AsyncSession, contribution_id: UUID, what: str) -> None:
    """What a reviewer assessed does not change silently: consent and evidence links are edited only before review starts (DRAFT or SUBMITTED)."""
    st = (await db.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).scalar_one()
    if st not in ("DRAFT", "SUBMITTED"):
        raise HTTPException(status_code=409, detail=f"{what} can no longer be changed: the contribution is {st.lower().replace('_', ' ')}")


async def _insert_consent(
    db: AsyncSession,
    contribution_id: str,
    c: ConsentIn | AddConsentRequest,
    version_number: int,
) -> str:
    from datetime import datetime

    vf: datetime | None = None
    vu: datetime | None = None
    try:
        if c.valid_from:
            vf = datetime.fromisoformat(c.valid_from.replace("Z", "+00:00"))
        if c.valid_until:
            vu = datetime.fromisoformat(c.valid_until.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="valid_from and valid_until must be ISO 8601 dates") from exc

    row = (await db.execute(
        text("""
            INSERT INTO bso.consent_record (
                contribution_id, version_number, status,
                permitted_purposes, permitted_audiences,
                attribution_policy, spatial_precision_policy,
                redistribution_allowed, derivative_use_allowed, ai_processing_allowed,
                valid_from, valid_until, consent_text_version
            ) VALUES (
                CAST(:cid AS uuid), :ver, 'ACTIVE',
                CAST(:purposes AS text[]), CAST(:audiences AS text[]),
                :attr, :spatial,
                :redist, :deriv, :ai,
                :vf, :vu, :ctv
            )
            RETURNING id::text
        """),
        {
            "cid": contribution_id,
            "ver": version_number,
            "purposes": c.permitted_purposes,
            "audiences": c.permitted_audiences,
            "attr": c.attribution_policy,
            "spatial": c.spatial_precision_policy,
            "redist": c.redistribution_allowed,
            "deriv": c.derivative_use_allowed,
            "ai": c.ai_processing_allowed,
            "vf": vf,
            "vu": vu,
            "ctv": c.consent_text_version,
        },
    )).fetchone()
    return row.id


# ---------------------------------------------------------------------------
# POST /api/v1/contributions/
# ---------------------------------------------------------------------------

@router.post("/api/v1/contributions", status_code=201)
async def create_contribution(body: CreateContributionRequest, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_investigation(db, actor, body.investigation_id, "write")

    import json
    contrib_row = (await db.execute(
        text("""
            INSERT INTO bso.contribution
                (investigation_id, contribution_type, epistemic_class, content, owner_actor_id, status)
            VALUES (
                CAST(:inv_id AS uuid),
                :ctype,
                CAST(:epi AS bso.epistemic_class),
                CAST(:content AS jsonb),
                CAST(:owner AS uuid),
                :status
            )
            RETURNING id::text, created_at::text
        """),
        {
            "inv_id": str(body.investigation_id),
            "ctype": body.contribution_type,
            "epi": body.epistemic_class,
            "content": json.dumps(body.content),
            "owner": str(actor.id),
            "status": "SUBMITTED" if body.submit else "DRAFT",
        },
    )).fetchone()

    consent_id = await _insert_consent(db, contrib_row.id, body.consent, 1)

    return {
        "contribution_id": contrib_row.id,
        "consent_record_id": consent_id,
        "created_at": contrib_row.created_at,
    }


# ---------------------------------------------------------------------------
# GET /api/v1/investigations/{id}/contributions
# ---------------------------------------------------------------------------

@router.get("/api/v1/investigations/{investigation_id}/contributions")
async def list_contributions(
    investigation_id: UUID,
    db: DbDep, actor: OptionalActorDep,
    page: PageDep,
) -> list[ContributionSummary]:
    await policy.require_investigation(db, actor, investigation_id, "read")

    import json as _json

    rows = (await db.execute(
        text(f"""
            SELECT c.id, c.investigation_id, c.contribution_type,
                   c.epistemic_class::text, c.review_state::text, c.status,
                   c.content, c.created_at::text
            FROM bso.contribution c
            WHERE c.investigation_id = CAST(:inv_id AS uuid)
              AND c.status != 'WITHDRAWN'
              AND {policy.contribution_visible("c")}
            ORDER BY c.created_at, c.id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "inv_id": str(investigation_id), **policy.params(actor)},
    )).fetchall()

    return [
        ContributionSummary(
            id=str(r.id),
            investigation_id=str(r.investigation_id),
            contribution_type=r.contribution_type,
            epistemic_class=r.epistemic_class,
            review_state=r.review_state,
            status=r.status,
            content=_json.loads(r.content) if isinstance(r.content, str) else r.content,
            created_at=r.created_at,
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# GET /api/v1/contributions/{id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/contributions/{contribution_id}", response_model=ContributionDetail)
async def get_contribution(contribution_id: UUID, db: DbDep, actor: OptionalActorDep) -> ContributionDetail:
    import json as _json

    await policy.require_contribution(db, actor, contribution_id)

    row = (await db.execute(
        text("""
            SELECT id, investigation_id, contribution_type,
                   epistemic_class::text, review_state::text, status,
                   content, created_at::text
            FROM bso.contribution
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(contribution_id)},
    )).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Contribution not found")

    # Fetch the current active consent (highest version_number with status ACTIVE)
    cr = (await db.execute(
        text("""
            SELECT id, version_number, status,
                   permitted_purposes, permitted_audiences,
                   attribution_policy, spatial_precision_policy,
                   redistribution_allowed, derivative_use_allowed, ai_processing_allowed,
                   consent_text_version, created_at::text
            FROM bso.consent_record
            WHERE contribution_id = CAST(:cid AS uuid)
              AND status = 'ACTIVE'
            ORDER BY version_number DESC
            LIMIT 1
        """),
        {"cid": str(contribution_id)},
    )).fetchone()

    consent = None
    if cr is not None:
        consent = ConsentSummary(
            id=str(cr.id),
            version_number=cr.version_number,
            status=cr.status,
            permitted_purposes=list(cr.permitted_purposes),
            permitted_audiences=list(cr.permitted_audiences),
            attribution_policy=cr.attribution_policy,
            spatial_precision_policy=cr.spatial_precision_policy,
            redistribution_allowed=cr.redistribution_allowed,
            derivative_use_allowed=cr.derivative_use_allowed,
            ai_processing_allowed=cr.ai_processing_allowed,
            consent_text_version=cr.consent_text_version,
            created_at=cr.created_at,
        )

    content = _json.loads(row.content) if isinstance(row.content, str) else row.content

    return ContributionDetail(
        id=str(row.id),
        investigation_id=str(row.investigation_id),
        contribution_type=row.contribution_type,
        epistemic_class=row.epistemic_class,
        review_state=row.review_state,
        status=row.status,
        content=content,
        created_at=row.created_at,
        current_consent=consent,
    )


# ---------------------------------------------------------------------------
# POST /api/v1/contributions/{id}/consent
# ---------------------------------------------------------------------------

@router.post("/api/v1/contributions/{contribution_id}/consent", status_code=201)
async def add_consent_version(
    contribution_id: UUID,
    body: AddConsentRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, Any]:
    # Consent belongs to the contributor: only the owner adds a version (H2).
    await policy.require_contribution(db, actor, contribution_id, "own", lock=True)
    await _require_draft(db, contribution_id, "Consent")

    # Find next version number
    max_ver_row = (await db.execute(
        text("""
            SELECT COALESCE(MAX(version_number), 0) AS max_ver
            FROM bso.consent_record
            WHERE contribution_id = CAST(:cid AS uuid)
        """),
        {"cid": str(contribution_id)},
    )).fetchone()
    next_ver = max_ver_row.max_ver + 1

    # Supersede all current ACTIVE records for this contribution
    await db.execute(
        text("""
            UPDATE bso.consent_record
               SET status = 'SUPERSEDED'
             WHERE contribution_id = CAST(:cid AS uuid)
               AND status = 'ACTIVE'
        """),
        {"cid": str(contribution_id)},
    )

    consent_id = await _insert_consent(db, str(contribution_id), body, next_ver)

    return {"consent_record_id": consent_id, "version_number": next_ver}


# ---------------------------------------------------------------------------
# POST /api/v1/contributions/{id}/evidence-links
# ---------------------------------------------------------------------------

@router.post("/api/v1/contributions/{contribution_id}/evidence-links", status_code=201)
async def link_evidence(
    contribution_id: UUID,
    body: LinkEvidenceRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, str]:
    inv = await policy.require_contribution(db, actor, contribution_id, "own", lock=True)
    await _require_draft(db, contribution_id, "Evidence links")
    await policy.require_evidence_version_in(db, body.evidence_version_id, inv)

    ev = (await db.execute(
        text("SELECT id FROM bso.evidence_version WHERE id = CAST(:id AS uuid)"),
        {"id": str(body.evidence_version_id)},
    )).fetchone()
    if ev is None:
        raise HTTPException(status_code=422, detail="Evidence version not found")

    await db.execute(
        text("""
            INSERT INTO bso.contribution_evidence_link
                (contribution_id, evidence_version_id, relationship_type, rationale)
            VALUES (
                CAST(:cid AS uuid),
                CAST(:ev_id AS uuid),
                :rel_type,
                :rationale
            )
            ON CONFLICT DO NOTHING
        """),
        {
            "cid": str(contribution_id),
            "ev_id": str(body.evidence_version_id),
            "rel_type": body.relationship_type,
            "rationale": body.rationale,
        },
    )
    return {"status": "linked"}


# ---------------------------------------------------------------------------
# GET /api/v1/contributions/{id}/evidence-links
# ---------------------------------------------------------------------------

@router.get("/api/v1/contributions/{contribution_id}/evidence-links")
async def list_evidence_links(
    contribution_id: UUID,
    db: DbDep,
    actor: OptionalActorDep,
    page: PageDep,
) -> list[EvidenceLinkSummary]:
    await policy.require_contribution(db, actor, contribution_id)

    rows = (await db.execute(
        text("""
            SELECT evidence_version_id, relationship_type, rationale
            FROM bso.contribution_evidence_link
            WHERE contribution_id = CAST(:cid AS uuid)
            ORDER BY relationship_type, evidence_version_id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "cid": str(contribution_id)},
    )).fetchall()

    return [
        EvidenceLinkSummary(
            evidence_version_id=str(r.evidence_version_id),
            relationship_type=r.relationship_type,
            rationale=r.rationale,
        )
        for r in rows
    ]

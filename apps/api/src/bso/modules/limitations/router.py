"""Limitation and Claim API.

PO-050: POST /api/v1/limitations               — record an observability limitation
PO-051: GET  /api/v1/limitations/{id}          — fetch a limitation
PO-052: POST /api/v1/limitations/{id}/evidence-links  — link evidence version to limitation
PO-053: GET  /api/v1/evidence-versions/{id}/limitations — list limitations for evidence version

PO-060: POST /api/v1/investigations/{id}/claims  — record a claim
PO-061: GET  /api/v1/investigations/{id}/claims  — list claims for investigation
PO-062: POST /api/v1/claims/{id}/evidence        — link evidence version to claim
PO-063: GET  /api/v1/claims/{id}                 — fetch claim with evidence links

SQL note: use CAST(:p AS type); never :p::type (asyncpg positional param conflict).
"""

from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy import text

from bso import admission, policy
from bso.admission import PageDep
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep

log = logging.getLogger(__name__)
router = APIRouter(tags=["limitations"])

_VALID_CATEGORIES = {
    "OBSERVATION_AVAILABILITY",
    "DETECTION_CAPABILITY",
    "INTERPRETATION_CAPABILITY",
    "PROCESSING",
    "GOVERNANCE",
}

_VALID_RELATIONSHIP_TYPES = {"SUPPORTS", "CHALLENGES", "QUALIFIES", "CONTEXTUALISES"}

_VALID_EPISTEMIC_CLASSES = {"EMPIRICAL", "INFERRED", "SITUATED", "SPECULATIVE"}


# ---------------------------------------------------------------------------
# DB dependency (shared with processing module pattern)
# ---------------------------------------------------------------------------



# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------

class CreateLimitationRequest(BaseModel):
    limitation_type: str
    category: str
    description: str
    investigation_id: UUID  # required (M01-S3): access follows the investigation
    affected_area_geojson: dict | None = None   # GeoJSON MultiPolygon
    temporal_start: str | None = None           # ISO 8601
    temporal_end: str | None = None
    detectability_assessment: str | None = None
    assessment_method: str | None = None
    origin_source: str | None = None            # provenance / data source name

    @field_validator("affected_area_geojson")
    @classmethod
    def admissible_geometry(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        return None if v is None else admission.validate_aoi(v)  # vertex, size and validity bounds, canonical form

    @field_validator("temporal_start", "temporal_end")
    @classmethod
    def iso_instant(cls, v: str | None) -> str | None:
        if v is not None:
            admission.parse_instant(v)  # ValueError becomes a 422, not a 500
        return v

    @field_validator("category")
    @classmethod
    def valid_category(cls, v: str) -> str:
        if v not in _VALID_CATEGORIES:
            raise ValueError(f"category must be one of {sorted(_VALID_CATEGORIES)}")
        return v


class LimitationDetail(BaseModel):
    id: str
    limitation_type: str
    category: str
    description: str
    temporal_start: str | None
    temporal_end: str | None
    detectability_assessment: str | None
    assessment_method: str | None
    origin_source: str | None = None
    affected_area_geojson: str | None = None
    created_at: str


class LinkEvidenceToLimitationRequest(BaseModel):
    evidence_version_id: UUID
    rationale: str | None = None


class LimitationLinkSummary(BaseModel):
    limitation_id: str
    limitation_type: str
    category: str
    description: str
    rationale: str | None


class EvidenceLinkSummary(BaseModel):
    evidence_version_id: str
    evidence_title: str
    version_number: int
    rationale: str | None


class CreateClaimRequest(BaseModel):
    statement: str
    epistemic_class: str
    scope_description: str | None = None

    @field_validator("epistemic_class")
    @classmethod
    def valid_epistemic(cls, v: str) -> str:
        if v not in _VALID_EPISTEMIC_CLASSES:
            raise ValueError(f"epistemic_class must be one of {sorted(_VALID_EPISTEMIC_CLASSES)}")
        return v


class ClaimSummary(BaseModel):
    id: str
    statement: str
    epistemic_class: str
    review_state: str
    status: str
    scope_description: str | None
    created_at: str


class ClaimEvidenceLinkRequest(BaseModel):
    evidence_version_id: UUID
    relationship_type: str
    rationale: str | None = None

    @field_validator("relationship_type")
    @classmethod
    def valid_relationship(cls, v: str) -> str:
        if v not in _VALID_RELATIONSHIP_TYPES:
            raise ValueError(f"relationship_type must be one of {sorted(_VALID_RELATIONSHIP_TYPES)}")
        return v


class ClaimEvidenceLink(BaseModel):
    evidence_version_id: str
    relationship_type: str
    rationale: str | None


class ClaimDetail(ClaimSummary):
    investigation_id: str
    evidence_links: list[ClaimEvidenceLink] = []


# ---------------------------------------------------------------------------
# POST /api/v1/limitations
# ---------------------------------------------------------------------------

@router.post("/api/v1/limitations", status_code=201)
async def create_limitation(body: CreateLimitationRequest, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_investigation(db, actor, body.investigation_id, "write")
    from datetime import datetime

    t_start: datetime | None = None
    t_end: datetime | None = None
    if body.temporal_start:
        t_start = datetime.fromisoformat(body.temporal_start.replace("Z", "+00:00"))
    if body.temporal_end:
        t_end = datetime.fromisoformat(body.temporal_end.replace("Z", "+00:00"))

    if t_start and t_end and t_end < t_start:
        raise HTTPException(status_code=422, detail="temporal_end must be >= temporal_start")

    # Build ST_GeomFromGeoJSON insert or NULL
    params: dict = {
        "ltype": body.limitation_type,
        "cat": body.category,
        "desc": body.description,
        "ts": t_start,
        "te": t_end,
        "det": body.detectability_assessment,
        "meth": body.assessment_method,
        "inv_id": str(body.investigation_id),
        "origin": body.origin_source,
    }

    if body.affected_area_geojson:
        params["geom"] = json.dumps(body.affected_area_geojson)
        result = await db.execute(
            text("""
                INSERT INTO bso.limitation
                    (limitation_type, category, description, investigation_id,
                     affected_area, temporal_start, temporal_end,
                     detectability_assessment, assessment_method, origin_source)
                VALUES (:ltype, :cat, :desc, CAST(:inv_id AS uuid),
                        ST_GeomFromGeoJSON(:geom), :ts, :te, :det, :meth, :origin)
                RETURNING id, created_at::text
            """),
            params,
        )
    else:
        result = await db.execute(
            text("""
                INSERT INTO bso.limitation
                    (limitation_type, category, description, investigation_id,
                     temporal_start, temporal_end,
                     detectability_assessment, assessment_method, origin_source)
                VALUES (:ltype, :cat, :desc, CAST(:inv_id AS uuid),
                        :ts, :te, :det, :meth, :origin)
                RETURNING id, created_at::text
            """),
            params,
        )

    row = result.fetchone()
    return {"limitation_id": str(row.id), "created_at": row.created_at}


# ---------------------------------------------------------------------------
# GET /api/v1/limitations/{id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/limitations/{limitation_id}", response_model=LimitationDetail)
async def get_limitation(limitation_id: UUID, db: DbDep, actor: OptionalActorDep) -> LimitationDetail:
    await policy.require_child(db, actor, "limitation", limitation_id, "read")
    result = await db.execute(
        text("""
            SELECT id, limitation_type, category, description,
                   temporal_start::text, temporal_end::text,
                   detectability_assessment, assessment_method,
                   created_at::text
            FROM bso.limitation
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(limitation_id)},
    )
    r = result.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Limitation not found")
    return LimitationDetail(
        id=str(r.id),
        limitation_type=r.limitation_type,
        category=r.category,
        description=r.description,
        temporal_start=r.temporal_start,
        temporal_end=r.temporal_end,
        detectability_assessment=r.detectability_assessment,
        assessment_method=r.assessment_method,
        created_at=r.created_at,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/limitations/{id}/evidence-links
# ---------------------------------------------------------------------------

@router.get("/api/v1/limitations/{limitation_id}/evidence-links")
async def list_evidence_for_limitation(
    limitation_id: UUID,
    db: DbDep, actor: OptionalActorDep,
    page: PageDep,
) -> list[EvidenceLinkSummary]:
    await policy.require_child(db, actor, "limitation", limitation_id, "read")
    rows = await db.execute(
        text("""
            SELECT ev.id AS evidence_version_id, e.title AS evidence_title,
                   ev.version_number, ell.rationale
            FROM bso.evidence_limitation_link ell
            JOIN bso.evidence_version ev ON ev.id = ell.evidence_version_id
            JOIN bso.evidence e ON e.id = ev.evidence_id
            WHERE ell.limitation_id = CAST(:lim_id AS uuid)
            ORDER BY e.title, ev.version_number, ev.id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "lim_id": str(limitation_id)},
    )
    return [
        EvidenceLinkSummary(
            evidence_version_id=str(r.evidence_version_id),
            evidence_title=r.evidence_title,
            version_number=r.version_number,
            rationale=r.rationale,
        )
        for r in rows.fetchall()
    ]


# ---------------------------------------------------------------------------
# POST /api/v1/limitations/{id}/evidence-links
# ---------------------------------------------------------------------------

@router.post("/api/v1/limitations/{limitation_id}/evidence-links", status_code=201)
async def link_evidence_to_limitation(
    limitation_id: UUID,
    body: LinkEvidenceToLimitationRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, str]:
    inv = await policy.require_child(db, actor, "limitation", limitation_id, "write")
    await policy.require_evidence_version_in(db, body.evidence_version_id, inv)
    lim = await db.execute(
        text("SELECT id FROM bso.limitation WHERE id = CAST(:id AS uuid)"),
        {"id": str(limitation_id)},
    )
    if lim.fetchone() is None:
        raise HTTPException(status_code=404, detail="Limitation not found")

    ev = await db.execute(
        text("SELECT id FROM bso.evidence_version WHERE id = CAST(:id AS uuid)"),
        {"id": str(body.evidence_version_id)},
    )
    if ev.fetchone() is None:
        raise HTTPException(status_code=422, detail="Evidence version not found")

    await db.execute(
        text("""
            INSERT INTO bso.evidence_limitation_link
                (evidence_version_id, limitation_id, rationale)
            VALUES (CAST(:ev_id AS uuid), CAST(:lim_id AS uuid), :rationale)
            ON CONFLICT DO NOTHING
        """),
        {
            "ev_id": str(body.evidence_version_id),
            "lim_id": str(limitation_id),
            "rationale": body.rationale,
        },
    )
    return {"status": "linked"}


# ---------------------------------------------------------------------------
# GET /api/v1/evidence-versions/{id}/limitations
# ---------------------------------------------------------------------------

@router.get("/api/v1/evidence-versions/{version_id}/limitations")
async def list_limitations_for_version(
    version_id: UUID,
    db: DbDep,
    actor: OptionalActorDep,
    page: PageDep,
) -> list[LimitationLinkSummary]:
    await policy.require_evidence_version(db, actor, version_id)
    ev = await db.execute(
        text("SELECT id FROM bso.evidence_version WHERE id = CAST(:id AS uuid)"),
        {"id": str(version_id)},
    )
    if ev.fetchone() is None:
        raise HTTPException(status_code=404, detail="Evidence version not found")

    rows = await db.execute(
        text(f"""
            SELECT l.id, l.limitation_type, l.category, l.description, ell.rationale
            FROM bso.evidence_limitation_link ell
            JOIN bso.limitation l ON l.id = ell.limitation_id
            WHERE ell.evidence_version_id = CAST(:ver_id AS uuid) AND {policy.limitation_visible("l")}
            ORDER BY l.created_at, l.id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "ver_id": str(version_id), **policy.params(actor)},
    )
    return [
        LimitationLinkSummary(
            limitation_id=str(r.id),
            limitation_type=r.limitation_type,
            category=r.category,
            description=r.description,
            rationale=r.rationale,
        )
        for r in rows.fetchall()
    ]


# ---------------------------------------------------------------------------
# GET /api/v1/investigations/{id}/limitations
# ---------------------------------------------------------------------------

@router.get("/api/v1/investigations/{investigation_id}/limitations")
async def list_investigation_limitations(
    investigation_id: UUID,
    db: DbDep, actor: OptionalActorDep,
    page: PageDep,
) -> list[LimitationDetail]:
    await policy.require_investigation(db, actor, investigation_id, "read")
    rows = await db.execute(
        text(f"""
            SELECT DISTINCT l.id, l.limitation_type, l.category, l.description,
                   l.temporal_start::text, l.temporal_end::text,
                   l.detectability_assessment, l.assessment_method,
                   l.origin_source, ST_AsGeoJSON(l.affected_area) AS affected_area_geojson,
                   l.created_at::text
            FROM bso.limitation l
            WHERE l.investigation_id = CAST(:inv_id AS uuid) AND {policy.limitation_visible("l")}
            UNION
            SELECT DISTINCT l.id, l.limitation_type, l.category, l.description,
                   l.temporal_start::text, l.temporal_end::text,
                   l.detectability_assessment, l.assessment_method,
                   l.origin_source, ST_AsGeoJSON(l.affected_area) AS affected_area_geojson,
                   l.created_at::text
            FROM bso.limitation l
            JOIN bso.evidence_limitation_link ell ON ell.limitation_id = l.id
            JOIN bso.evidence_version ev ON ev.id = ell.evidence_version_id
            JOIN bso.investigation_evidence ie ON ie.evidence_id = ev.evidence_id
            WHERE ie.investigation_id = CAST(:inv_id AS uuid) AND {policy.limitation_visible("l")}
            ORDER BY created_at DESC, id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "inv_id": str(investigation_id), **policy.params(actor)},
    )
    return [
        LimitationDetail(
            id=str(r.id),
            limitation_type=r.limitation_type,
            category=r.category,
            description=r.description,
            temporal_start=r.temporal_start,
            temporal_end=r.temporal_end,
            detectability_assessment=r.detectability_assessment,
            assessment_method=r.assessment_method,
            origin_source=r.origin_source,
            affected_area_geojson=r.affected_area_geojson,
            created_at=r.created_at,
        )
        for r in rows.fetchall()
    ]


# ---------------------------------------------------------------------------
# POST /api/v1/investigations/{id}/claims
# ---------------------------------------------------------------------------

@router.post("/api/v1/investigations/{investigation_id}/claims", status_code=201)
async def create_claim(
    investigation_id: UUID,
    body: CreateClaimRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "write")

    result = await db.execute(
        text("""
            INSERT INTO bso.claim
                (investigation_id, statement, epistemic_class, scope_description)
            VALUES (
                CAST(:inv_id AS uuid),
                :statement,
                CAST(:epi AS bso.epistemic_class),
                :scope
            )
            RETURNING id, created_at::text
        """),
        {
            "inv_id": str(investigation_id),
            "statement": body.statement,
            "epi": body.epistemic_class,
            "scope": body.scope_description,
        },
    )
    row = result.fetchone()
    return {"claim_id": str(row.id), "created_at": row.created_at}


# ---------------------------------------------------------------------------
# GET /api/v1/investigations/{id}/claims
# ---------------------------------------------------------------------------

@router.get("/api/v1/investigations/{investigation_id}/claims")
async def list_claims(
    investigation_id: UUID,
    db: DbDep, actor: OptionalActorDep,
    page: PageDep,
) -> list[ClaimSummary]:
    await policy.require_investigation(db, actor, investigation_id, "read")

    rows = await db.execute(
        text("""
            SELECT id, statement, epistemic_class::text, review_state::text,
                   status, scope_description, created_at::text
            FROM bso.claim
            WHERE investigation_id = CAST(:inv_id AS uuid)
            ORDER BY created_at, id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "inv_id": str(investigation_id)},
    )
    return [
        ClaimSummary(
            id=str(r.id),
            statement=r.statement,
            epistemic_class=r.epistemic_class,
            review_state=r.review_state,
            status=r.status,
            scope_description=r.scope_description,
            created_at=r.created_at,
        )
        for r in rows.fetchall()
    ]


# ---------------------------------------------------------------------------
# POST /api/v1/claims/{id}/evidence
# ---------------------------------------------------------------------------

@router.post("/api/v1/claims/{claim_id}/evidence", status_code=201)
async def link_evidence_to_claim(
    claim_id: UUID,
    body: ClaimEvidenceLinkRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, str]:
    inv = await policy.require_child(db, actor, "claim", claim_id, "write")
    await policy.require_evidence_version_in(db, body.evidence_version_id, inv)
    claim = await db.execute(
        text("SELECT id FROM bso.claim WHERE id = CAST(:id AS uuid)"),
        {"id": str(claim_id)},
    )
    if claim.fetchone() is None:
        raise HTTPException(status_code=404, detail="Claim not found")

    ev = await db.execute(
        text("SELECT id FROM bso.evidence_version WHERE id = CAST(:id AS uuid)"),
        {"id": str(body.evidence_version_id)},
    )
    if ev.fetchone() is None:
        raise HTTPException(status_code=422, detail="Evidence version not found")

    await db.execute(
        text("""
            INSERT INTO bso.claim_evidence_link
                (claim_id, evidence_version_id, relationship_type, rationale)
            VALUES (
                CAST(:claim_id AS uuid),
                CAST(:ev_id AS uuid),
                :rel_type,
                :rationale
            )
            ON CONFLICT DO NOTHING
        """),
        {
            "claim_id": str(claim_id),
            "ev_id": str(body.evidence_version_id),
            "rel_type": body.relationship_type,
            "rationale": body.rationale,
        },
    )
    return {"status": "linked"}


# ---------------------------------------------------------------------------
# GET /api/v1/claims/{id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/claims/{claim_id}", response_model=ClaimDetail)
async def get_claim(claim_id: UUID, db: DbDep, actor: OptionalActorDep) -> ClaimDetail:
    await policy.require_child(db, actor, "claim", claim_id, "read")
    result = await db.execute(
        text("""
            SELECT id, investigation_id, statement, epistemic_class::text,
                   review_state::text, status, scope_description, created_at::text
            FROM bso.claim
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(claim_id)},
    )
    r = result.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Claim not found")

    links_rows = await db.execute(
        text("""
            SELECT evidence_version_id, relationship_type, rationale
            FROM bso.claim_evidence_link
            WHERE claim_id = CAST(:claim_id AS uuid)
            ORDER BY relationship_type
        """),
        {"claim_id": str(claim_id)},
    )
    links = [
        ClaimEvidenceLink(
            evidence_version_id=str(lr.evidence_version_id),
            relationship_type=lr.relationship_type,
            rationale=lr.rationale,
        )
        for lr in links_rows.fetchall()
    ]

    return ClaimDetail(
        id=str(r.id),
        investigation_id=str(r.investigation_id),
        statement=r.statement,
        epistemic_class=r.epistemic_class,
        review_state=r.review_state,
        status=r.status,
        scope_description=r.scope_description,
        created_at=r.created_at,
        evidence_links=links,
    )

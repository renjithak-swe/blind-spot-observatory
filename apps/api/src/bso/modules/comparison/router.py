"""Comparison assessment and disagreement API — E06.

PO-070: POST /api/v1/comparison-assessments
PO-071: GET  /api/v1/comparison-assessments/{id}
PO-072: GET  /api/v1/investigations/{id}/comparison-assessments
PO-073: POST /api/v1/comparison-assessments/{id}/disagreements
PO-074: GET  /api/v1/comparison-assessments/{id}/disagreements
PO-075: GET  /api/v1/disagreements/{id}
PO-076: POST /api/v1/disagreements/{id}/claim-links

A comparison is purpose-driven: suitability must be declared before metrics are
meaningful.  Disagreement records carry their own metric_results JSONB so the
calculation context (grid, mask, units) lives beside the numbers.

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

from bso import policy
from bso.admission import PageDep
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep

log = logging.getLogger(__name__)
router = APIRouter(tags=["comparison"])

_SUITABILITY_VALUES = {"DIRECT", "TRANSFORMED", "CONDITIONAL", "UNSUITABLE"}
_DISAGREEMENT_TYPES = {
    "SENSOR_DISAGREEMENT",
    "PROCESSING_DISAGREEMENT",
    "EVIDENCE_INTERPRETATION_DISAGREEMENT",
}
_DISAGREEMENT_STATUSES = {
    "IDENTIFIED", "UNDER_ASSESSMENT", "UNRESOLVED",
    "PARTIALLY_RECONCILED", "CORROBORATED",
    "CONTEXTUAL_DIFFERENCE", "COMPARISON_INVALIDATED",
}




# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------

class ComparisonInputSpec(BaseModel):
    evidence_version_id: UUID
    input_role: str | None = None


class CreateComparisonAssessmentRequest(BaseModel):
    investigation_id: UUID
    purpose: str
    suitability: str
    temporal_assessment: dict[str, Any]
    spatial_assessment: dict[str, Any]
    spectral_assessment: dict[str, Any]
    processing_assessment: dict[str, Any]
    quality_assessment: dict[str, Any]
    measurement_support_assessment: dict[str, Any] = {}
    rationale: str
    assessment_method: str | None = None
    assessment_version: str | None = None
    inputs: list[ComparisonInputSpec]

    @field_validator("suitability")
    @classmethod
    def valid_suitability(cls, v: str) -> str:
        if v not in _SUITABILITY_VALUES:
            raise ValueError(f"suitability must be one of {sorted(_SUITABILITY_VALUES)}")
        return v

    @field_validator("inputs")
    @classmethod
    def at_least_two_inputs(cls, v: list[ComparisonInputSpec]) -> list[ComparisonInputSpec]:
        if len(v) < 2:
            raise ValueError("at least 2 inputs are required for a comparison")
        return v


class ComparisonInputDetail(BaseModel):
    evidence_version_id: str
    input_role: str | None


class ComparisonAssessmentDetail(BaseModel):
    id: str
    investigation_id: str
    purpose: str
    suitability: str
    temporal_assessment: dict
    spatial_assessment: dict
    spectral_assessment: dict
    processing_assessment: dict
    quality_assessment: dict
    measurement_support_assessment: dict
    rationale: str
    assessment_method: str | None
    assessment_version: str | None
    created_at: str
    inputs: list[ComparisonInputDetail] = []


class ComparisonAssessmentSummary(BaseModel):
    id: str
    purpose: str
    suitability: str
    created_at: str


class CreateDisagreementRequest(BaseModel):
    disagreement_type: str
    metric_results: dict[str, Any] = {}
    interpretation: str | None = None
    spatial_difference_uri: str | None = None

    @field_validator("disagreement_type")
    @classmethod
    def valid_type(cls, v: str) -> str:
        if v not in _DISAGREEMENT_TYPES:
            raise ValueError(f"disagreement_type must be one of {sorted(_DISAGREEMENT_TYPES)}")
        return v


class DisagreementDetail(BaseModel):
    id: str
    comparison_assessment_id: str
    disagreement_type: str
    status: str
    metric_results: dict
    spatial_difference_uri: str | None
    interpretation: str | None
    created_at: str
    updated_at: str
    claim_links: list[dict] = []


_CLAIM_DISAGREEMENT_RELATIONSHIP_TYPES = {"CHALLENGED_BY", "CORROBORATED_BY", "QUALIFIED_BY"}


class LinkClaimToDisagreementRequest(BaseModel):
    claim_id: UUID
    relationship_type: str
    rationale: str | None = None

    @field_validator("relationship_type")
    @classmethod
    def valid_rel_type(cls, v: str) -> str:
        if v not in _CLAIM_DISAGREEMENT_RELATIONSHIP_TYPES:
            raise ValueError(
                f"relationship_type must be one of {sorted(_CLAIM_DISAGREEMENT_RELATIONSHIP_TYPES)}"
            )
        return v


# ---------------------------------------------------------------------------
# POST /api/v1/comparison-assessments
# ---------------------------------------------------------------------------

@router.post("/api/v1/comparison-assessments", status_code=201)
async def create_comparison_assessment(
    body: CreateComparisonAssessmentRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, Any]:
    await policy.require_investigation(db, actor, body.investigation_id, "write")

    for inp in body.inputs:  # inputs must belong to this investigation
        await policy.require_evidence_version_in(db, inp.evidence_version_id, body.investigation_id)
    for inp in body.inputs:
        ev = await db.execute(
            text("SELECT id FROM bso.evidence_version WHERE id = CAST(:id AS uuid)"),
            {"id": str(inp.evidence_version_id)},
        )
        if ev.fetchone() is None:
            raise HTTPException(
                status_code=422,
                detail=f"Evidence version {inp.evidence_version_id} not found",
            )

    result = await db.execute(
        text("""
            INSERT INTO bso.comparison_assessment (
                investigation_id, purpose, suitability,
                temporal_assessment, spatial_assessment, spectral_assessment,
                processing_assessment, quality_assessment, measurement_support_assessment,
                rationale, assessment_method, assessment_version
            ) VALUES (
                CAST(:inv_id AS uuid), :purpose,
                CAST(:suit AS bso.comparison_suitability),
                CAST(:temporal AS jsonb), CAST(:spatial AS jsonb),
                CAST(:spectral AS jsonb), CAST(:processing AS jsonb),
                CAST(:quality AS jsonb), CAST(:msa AS jsonb),
                :rationale, :method, :version
            )
            RETURNING id, created_at::text
        """),
        {
            "inv_id": str(body.investigation_id),
            "purpose": body.purpose,
            "suit": body.suitability,
            "temporal": json.dumps(body.temporal_assessment),
            "spatial": json.dumps(body.spatial_assessment),
            "spectral": json.dumps(body.spectral_assessment),
            "processing": json.dumps(body.processing_assessment),
            "quality": json.dumps(body.quality_assessment),
            "msa": json.dumps(body.measurement_support_assessment),
            "rationale": body.rationale,
            "method": body.assessment_method,
            "version": body.assessment_version,
        },
    )
    row = result.fetchone()
    assessment_id = str(row.id)

    for inp in body.inputs:
        await db.execute(
            text("""
                INSERT INTO bso.comparison_input (comparison_assessment_id, evidence_version_id, input_role)
                VALUES (CAST(:ca_id AS uuid), CAST(:ev_id AS uuid), :role)
            """),
            {
                "ca_id": assessment_id,
                "ev_id": str(inp.evidence_version_id),
                "role": inp.input_role,
            },
        )

    return {"assessment_id": assessment_id, "created_at": row.created_at}


# ---------------------------------------------------------------------------
# GET /api/v1/comparison-assessments/{id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/comparison-assessments/{assessment_id}", response_model=ComparisonAssessmentDetail)
async def get_comparison_assessment(assessment_id: UUID, db: DbDep, actor: OptionalActorDep) -> ComparisonAssessmentDetail:
    await policy.require_child(db, actor, "comparison_assessment", assessment_id, "read")
    result = await db.execute(
        text("""
            SELECT id, investigation_id, purpose, suitability::text,
                   temporal_assessment, spatial_assessment, spectral_assessment,
                   processing_assessment, quality_assessment, measurement_support_assessment,
                   rationale, assessment_method, assessment_version,
                   created_at::text
            FROM bso.comparison_assessment
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(assessment_id)},
    )
    r = result.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Comparison assessment not found")

    inputs_rows = await db.execute(
        text("""
            SELECT evidence_version_id, input_role
            FROM bso.comparison_input
            WHERE comparison_assessment_id = CAST(:id AS uuid)
        """),
        {"id": str(assessment_id)},
    )

    def _jsonb(val: Any) -> dict:
        return json.loads(val) if isinstance(val, str) else (val or {})

    return ComparisonAssessmentDetail(
        id=str(r.id),
        investigation_id=str(r.investigation_id),
        purpose=r.purpose,
        suitability=r.suitability,
        temporal_assessment=_jsonb(r.temporal_assessment),
        spatial_assessment=_jsonb(r.spatial_assessment),
        spectral_assessment=_jsonb(r.spectral_assessment),
        processing_assessment=_jsonb(r.processing_assessment),
        quality_assessment=_jsonb(r.quality_assessment),
        measurement_support_assessment=_jsonb(r.measurement_support_assessment),
        rationale=r.rationale,
        assessment_method=r.assessment_method,
        assessment_version=r.assessment_version,
        created_at=r.created_at,
        inputs=[
            ComparisonInputDetail(
                evidence_version_id=str(ir.evidence_version_id),
                input_role=ir.input_role,
            )
            for ir in inputs_rows.fetchall()
        ],
    )


# ---------------------------------------------------------------------------
# GET /api/v1/investigations/{id}/comparison-assessments
# ---------------------------------------------------------------------------

@router.get("/api/v1/investigations/{investigation_id}/comparison-assessments")
async def list_comparison_assessments(
    investigation_id: UUID,
    db: DbDep, actor: OptionalActorDep,
    page: PageDep,
) -> list[ComparisonAssessmentSummary]:
    await policy.require_investigation(db, actor, investigation_id, "read")

    rows = await db.execute(
        text("""
            SELECT id, purpose, suitability::text, created_at::text
            FROM bso.comparison_assessment
            WHERE investigation_id = CAST(:inv_id AS uuid)
            ORDER BY created_at, id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "inv_id": str(investigation_id)},
    )
    return [
        ComparisonAssessmentSummary(id=str(r.id), purpose=r.purpose,
                                   suitability=r.suitability, created_at=r.created_at)
        for r in rows.fetchall()
    ]


# ---------------------------------------------------------------------------
# POST /api/v1/comparison-assessments/{id}/disagreements
# ---------------------------------------------------------------------------

@router.post("/api/v1/comparison-assessments/{assessment_id}/disagreements", status_code=201)
async def create_disagreement(
    assessment_id: UUID,
    body: CreateDisagreementRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, Any]:
    await policy.require_child(db, actor, "comparison_assessment", assessment_id, "write")
    ca = await db.execute(
        text("SELECT id FROM bso.comparison_assessment WHERE id = CAST(:id AS uuid)"),
        {"id": str(assessment_id)},
    )
    if ca.fetchone() is None:
        raise HTTPException(status_code=404, detail="Comparison assessment not found")

    result = await db.execute(
        text("""
            INSERT INTO bso.disagreement
                (comparison_assessment_id, disagreement_type, metric_results,
                 interpretation, spatial_difference_uri)
            VALUES (
                CAST(:ca_id AS uuid),
                CAST(:dtype AS bso.disagreement_type),
                CAST(:metrics AS jsonb),
                :interp, :spatial_uri
            )
            RETURNING id, created_at::text
        """),
        {
            "ca_id": str(assessment_id),
            "dtype": body.disagreement_type,
            "metrics": json.dumps(body.metric_results),
            "interp": body.interpretation,
            "spatial_uri": body.spatial_difference_uri,
        },
    )
    row = result.fetchone()
    return {"disagreement_id": str(row.id), "created_at": row.created_at}


# ---------------------------------------------------------------------------
# GET /api/v1/comparison-assessments/{id}/disagreements
# ---------------------------------------------------------------------------

@router.get("/api/v1/comparison-assessments/{assessment_id}/disagreements")
async def list_disagreements(
    assessment_id: UUID,
    db: DbDep, actor: OptionalActorDep,
    page: PageDep,
) -> list[dict[str, Any]]:
    await policy.require_child(db, actor, "comparison_assessment", assessment_id, "read")
    ca = await db.execute(
        text("SELECT id FROM bso.comparison_assessment WHERE id = CAST(:id AS uuid)"),
        {"id": str(assessment_id)},
    )
    if ca.fetchone() is None:
        raise HTTPException(status_code=404, detail="Comparison assessment not found")

    rows = await db.execute(
        text("""
            SELECT id, disagreement_type::text, status, interpretation,
                   created_at::text
            FROM bso.disagreement
            WHERE comparison_assessment_id = CAST(:ca_id AS uuid)
            ORDER BY created_at, id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "ca_id": str(assessment_id)},
    )
    return [
        {"id": str(r.id), "disagreement_type": r.disagreement_type,
         "status": r.status, "interpretation": r.interpretation,
         "created_at": r.created_at}
        for r in rows.fetchall()
    ]


# ---------------------------------------------------------------------------
# GET /api/v1/disagreements/{id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/disagreements/{disagreement_id}", response_model=DisagreementDetail)
async def get_disagreement(disagreement_id: UUID, db: DbDep, actor: OptionalActorDep) -> DisagreementDetail:
    await policy.require_child(db, actor, "disagreement", disagreement_id, "read")
    result = await db.execute(
        text("""
            SELECT id, comparison_assessment_id, disagreement_type::text, status,
                   metric_results, spatial_difference_uri, interpretation,
                   created_at::text, updated_at::text
            FROM bso.disagreement
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(disagreement_id)},
    )
    r = result.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Disagreement not found")

    links_rows = await db.execute(
        text("""
            SELECT claim_id, relationship_type, rationale
            FROM bso.claim_disagreement_link
            WHERE disagreement_id = CAST(:did AS uuid)
        """),
        {"did": str(disagreement_id)},
    )

    def _jsonb(val: Any) -> dict:
        return json.loads(val) if isinstance(val, str) else (val or {})

    return DisagreementDetail(
        id=str(r.id),
        comparison_assessment_id=str(r.comparison_assessment_id),
        disagreement_type=r.disagreement_type,
        status=r.status,
        metric_results=_jsonb(r.metric_results),
        spatial_difference_uri=r.spatial_difference_uri,
        interpretation=r.interpretation,
        created_at=r.created_at,
        updated_at=r.updated_at,
        claim_links=[
            {"claim_id": str(lr.claim_id), "relationship_type": lr.relationship_type,
             "rationale": lr.rationale}
            for lr in links_rows.fetchall()
        ],
    )


# ---------------------------------------------------------------------------
# POST /api/v1/disagreements/{id}/claim-links
# ---------------------------------------------------------------------------

@router.post("/api/v1/disagreements/{disagreement_id}/claim-links", status_code=201)
async def link_claim_to_disagreement(
    disagreement_id: UUID,
    body: LinkClaimToDisagreementRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, str]:
    inv = await policy.require_child(db, actor, "disagreement", disagreement_id, "write")
    # The claim must be visible and belong to the same investigation (no cross-investigation links).
    if await policy.require_child(db, actor, "claim", body.claim_id) != inv:
        raise HTTPException(status_code=422, detail="claim belongs to another investigation")
    dis = await db.execute(
        text("SELECT id FROM bso.disagreement WHERE id = CAST(:id AS uuid)"),
        {"id": str(disagreement_id)},
    )
    if dis.fetchone() is None:
        raise HTTPException(status_code=404, detail="Disagreement not found")

    claim = await db.execute(
        text("SELECT id FROM bso.claim WHERE id = CAST(:id AS uuid)"),
        {"id": str(body.claim_id)},
    )
    if claim.fetchone() is None:
        raise HTTPException(status_code=422, detail="Claim not found")

    await db.execute(
        text("""
            INSERT INTO bso.claim_disagreement_link
                (claim_id, disagreement_id, relationship_type, rationale)
            VALUES (
                CAST(:claim_id AS uuid),
                CAST(:dis_id AS uuid),
                :rel_type,
                :rationale
            )
            ON CONFLICT DO NOTHING
        """),
        {
            "claim_id": str(body.claim_id),
            "dis_id": str(disagreement_id),
            "rel_type": body.relationship_type,
            "rationale": body.rationale,
        },
    )
    return {"status": "linked"}

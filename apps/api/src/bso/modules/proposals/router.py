"""Observation Proposal API.

E11-001: POST  /api/v1/proposals/                       — create proposal
E11-002: GET   /api/v1/investigations/{id}/proposals    — list proposals for investigation
E11-003: GET   /api/v1/proposals/{id}                   — get proposal detail
E11-004: PATCH /api/v1/proposals/{id}/status            — update status (steward/reviewer action)

All spatial and temporal fields are nullable — unknown values remain unknown.
ACCEPTED status does not imply fieldwork was completed.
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
from bso.auth import ActorDep, OptionalActorDep, StewardDep
from bso.db.session import DbDep

log = logging.getLogger(__name__)
router = APIRouter(tags=["proposals"])

_VALID_STATUSES = {"PROPOSED", "UNDER_REVIEW", "ACCEPTED", "REJECTED", "DEFERRED", "COMPLETED"}




# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------

class CreateProposalRequest(BaseModel):
    investigation_id: UUID
    question: str
    target_variables: dict
    proposed_method: dict
    # Optional links to what motivated this proposal
    originating_limitation_id: UUID | None = None
    originating_disagreement_id: UUID | None = None
    originating_contribution_id: UUID | None = None
    # Spatial and temporal scope — all intentionally optional (unknown stays unknown)
    proposed_frequency: str | None = None
    proposed_duration: str | None = None
    equipment_or_source: str | None = None
    validation_requirements: str | None = None


class ProposalSummary(BaseModel):
    id: str
    investigation_id: str
    question: str
    status: str
    originating_limitation_id: str | None
    originating_disagreement_id: str | None
    created_at: str


class ProposalDetail(ProposalSummary):
    target_variables: dict
    proposed_method: dict
    originating_contribution_id: str | None
    proposed_frequency: str | None
    proposed_duration: str | None
    equipment_or_source: str | None
    validation_requirements: str | None


class UpdateProposalStatusRequest(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        if v not in _VALID_STATUSES:
            raise ValueError(f"status must be one of {sorted(_VALID_STATUSES)}")
        return v


# ---------------------------------------------------------------------------
# POST /api/v1/proposals/
# ---------------------------------------------------------------------------

@router.post("/api/v1/proposals", status_code=201)
async def create_proposal(body: CreateProposalRequest, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    theme = body.proposed_method.get("theme")
    if theme is not None and theme not in {"SOUND_SENSING", "ECOLOGY", "WATER_QUALITY", "COMMUNITY", "OTHER"}:
        raise HTTPException(status_code=422, detail="proposed_method.theme is not a known theme")
    await policy.require_investigation(db, actor, body.investigation_id, "write")

    # Originating records must be visible and belong to the same investigation.
    same = str(body.investigation_id)
    if body.originating_limitation_id and str(await policy.require_child(db, actor, "limitation", body.originating_limitation_id)) != same:
        raise HTTPException(status_code=422, detail="originating_limitation_id belongs to another investigation")
    if body.originating_disagreement_id and str(await policy.require_child(db, actor, "disagreement", body.originating_disagreement_id)) != same:
        raise HTTPException(status_code=422, detail="originating_disagreement_id belongs to another investigation")
    if body.originating_contribution_id and str(await policy.require_contribution(db, actor, body.originating_contribution_id)) != same:
        raise HTTPException(status_code=422, detail="originating_contribution_id belongs to another investigation")

    # Validate optional FK references
    if body.originating_limitation_id:
        lim = (await db.execute(
            text("SELECT id FROM bso.limitation WHERE id = CAST(:id AS uuid)"),
            {"id": str(body.originating_limitation_id)},
        )).fetchone()
        if lim is None:
            raise HTTPException(status_code=422, detail="originating_limitation_id not found")

    if body.originating_disagreement_id:
        dis = (await db.execute(
            text("SELECT id FROM bso.disagreement WHERE id = CAST(:id AS uuid)"),
            {"id": str(body.originating_disagreement_id)},
        )).fetchone()
        if dis is None:
            raise HTTPException(status_code=422, detail="originating_disagreement_id not found")

    if body.originating_contribution_id:
        con = (await db.execute(
            text("SELECT id FROM bso.contribution WHERE id = CAST(:id AS uuid)"),
            {"id": str(body.originating_contribution_id)},
        )).fetchone()
        if con is None:
            raise HTTPException(status_code=422, detail="originating_contribution_id not found")

    row = (await db.execute(
        text("""
            INSERT INTO bso.observation_proposal (
                investigation_id, question, target_variables, proposed_method,
                originating_limitation_id, originating_disagreement_id,
                originating_contribution_id, proposed_frequency, proposed_duration,
                equipment_or_source, validation_requirements, owner_actor_id
            ) VALUES (
                CAST(:inv_id AS uuid),
                :question,
                CAST(:tvars AS jsonb),
                CAST(:method AS jsonb),
                CAST(:lim_id AS uuid),
                CAST(:dis_id AS uuid),
                CAST(:con_id AS uuid),
                :freq, :dur, :equip, :valid, CAST(:owner AS uuid)
            )
            RETURNING id::text, created_at::text
        """),
        {
            "inv_id": str(body.investigation_id),
            "question": body.question,
            "tvars": json.dumps(body.target_variables),
            "method": json.dumps(body.proposed_method),
            "lim_id": str(body.originating_limitation_id) if body.originating_limitation_id else None,
            "dis_id": str(body.originating_disagreement_id) if body.originating_disagreement_id else None,
            "con_id": str(body.originating_contribution_id) if body.originating_contribution_id else None,
            "freq": body.proposed_frequency,
            "dur": body.proposed_duration,
            "equip": body.equipment_or_source,
            "owner": str(actor.id),
            "valid": body.validation_requirements,
        },
    )).fetchone()

    return {"proposal_id": row.id, "created_at": row.created_at}


# ---------------------------------------------------------------------------
# GET /api/v1/investigations/{id}/proposals
# ---------------------------------------------------------------------------

@router.get("/api/v1/investigations/{investigation_id}/proposals")
async def list_proposals(
    investigation_id: UUID,
    db: DbDep, actor: OptionalActorDep,
    page: PageDep,
) -> list[ProposalSummary]:
    await policy.require_investigation(db, actor, investigation_id, "read")

    rows = (await db.execute(
        text("""
            SELECT id, investigation_id, question, status,
                   originating_limitation_id, originating_disagreement_id, created_at::text
            FROM bso.observation_proposal
            WHERE investigation_id = CAST(:inv_id AS uuid)
            ORDER BY created_at, id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "inv_id": str(investigation_id)},
    )).fetchall()

    return [
        ProposalSummary(
            id=str(r.id),
            investigation_id=str(r.investigation_id),
            question=r.question,
            status=r.status,
            originating_limitation_id=str(r.originating_limitation_id) if r.originating_limitation_id else None,
            originating_disagreement_id=str(r.originating_disagreement_id) if r.originating_disagreement_id else None,
            created_at=r.created_at,
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# GET /api/v1/proposals/{id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/proposals/{proposal_id}", response_model=ProposalDetail)
async def get_proposal(proposal_id: UUID, db: DbDep, actor: OptionalActorDep) -> ProposalDetail:
    await policy.require_child(db, actor, "observation_proposal", proposal_id)
    row = (await db.execute(
        text("""
            SELECT id, investigation_id, question, status,
                   target_variables, proposed_method,
                   originating_limitation_id, originating_disagreement_id,
                   originating_contribution_id, proposed_frequency, proposed_duration,
                   equipment_or_source, validation_requirements, created_at::text
            FROM bso.observation_proposal
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(proposal_id)},
    )).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Proposal not found")

    tvars = json.loads(row.target_variables) if isinstance(row.target_variables, str) else row.target_variables
    method = json.loads(row.proposed_method) if isinstance(row.proposed_method, str) else row.proposed_method

    return ProposalDetail(
        id=str(row.id),
        investigation_id=str(row.investigation_id),
        question=row.question,
        status=row.status,
        target_variables=tvars,
        proposed_method=method,
        originating_limitation_id=str(row.originating_limitation_id) if row.originating_limitation_id else None,
        originating_disagreement_id=str(row.originating_disagreement_id) if row.originating_disagreement_id else None,
        originating_contribution_id=str(row.originating_contribution_id) if row.originating_contribution_id else None,
        proposed_frequency=row.proposed_frequency,
        proposed_duration=row.proposed_duration,
        equipment_or_source=row.equipment_or_source,
        validation_requirements=row.validation_requirements,
        created_at=row.created_at,
    )


# ---------------------------------------------------------------------------
# PATCH /api/v1/proposals/{id}/status
# ---------------------------------------------------------------------------

@router.patch("/api/v1/proposals/{proposal_id}/status", status_code=200)
async def update_proposal_status(
    proposal_id: UUID,
    body: UpdateProposalStatusRequest,
    db: DbDep,
    actor: StewardDep,
) -> dict[str, str]:
    await policy.require_steward(db, actor)
    await policy.require_child(db, actor, "observation_proposal", proposal_id, lock=False)
    row = (await db.execute(
        text("SELECT id FROM bso.observation_proposal WHERE id = CAST(:id AS uuid) FOR UPDATE"),
        {"id": str(proposal_id)},
    )).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Proposal not found")

    await db.execute(
        text("UPDATE bso.observation_proposal SET status = :status WHERE id = CAST(:pid AS uuid)"),
        {"status": body.status, "pid": str(proposal_id)},
    )
    return {"status": body.status}

"""Review and Withdrawal API.

E10-001: POST  /api/v1/contributions/{id}/reviews    — submit review (append-only; DB trigger blocks UPDATE)
E10-002: GET   /api/v1/contributions/{id}/reviews    — full review history (rejected content not hidden)
E10-003: PATCH /api/v1/contributions/{id}/status     — steward updates contribution status
E10-004: POST  /api/v1/contributions/{id}/withdrawal — contributor requests withdrawal
E10-005: GET   /api/v1/withdrawals/{id}              — steward inspects request + dependency count
E10-006: PATCH /api/v1/withdrawals/{id}              — steward records decision

SQL note: use CAST(:p AS type); never :p::type (asyncpg positional param conflict).
"""

from __future__ import annotations

import logging
from datetime import UTC
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import text

from bso import policy
from bso.admission import PageDep
from bso.auth import ActorDep, OptionalActorDep, StewardDep
from bso.db.session import DbDep

log = logging.getLogger(__name__)
router = APIRouter(tags=["reviews"])

_REVIEW_OUTCOMES = {"ACCEPTED", "NEEDS_REVISION", "REJECTED", "DISPUTED", "RESTRICTED"}
_CONTRIBUTION_STATUSES = {
    "DRAFT", "SUBMITTED", "UNDER_REVIEW", "ACCEPTED", "NEEDS_REVISION",
    "REJECTED", "RESTRICTED", "WITHDRAWAL_REQUESTED", "WITHDRAWN", "PARTIALLY_WITHDRAWN",
}
_WITHDRAWAL_REASONS = {
    "CONSENT_WITHDRAWN", "PERSONAL_DATA", "INCORRECT_DATA",
    "RIGHTS_CONFLICT", "SAFETY_CONCERN", "OTHER",
}
_STEWARDSHIP_DECISIONS = {"REDACT", "RESTRICT", "DELETE", "DEFER", "REJECT_REQUEST"}




# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------

class SubmitReviewRequest(BaseModel):
    # The reviewer role is never client-supplied (C2): it comes from the actor's assignment.
    # extra="forbid" rejects a `reviewer_role` field instead of silently ignoring it.
    model_config = ConfigDict(extra="forbid")

    outcome: str
    rationale: str

    @field_validator("outcome")
    @classmethod
    def valid_outcome(cls, v: str) -> str:
        if v not in _REVIEW_OUTCOMES:
            raise ValueError(f"outcome must be one of {sorted(_REVIEW_OUTCOMES)}")
        return v


class ReviewSummary(BaseModel):
    id: str
    reviewer_role: str
    outcome: str
    rationale: str
    reviewed_at: str


class UpdateContributionStatusRequest(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        if v not in _CONTRIBUTION_STATUSES:
            raise ValueError(f"status must be one of {sorted(_CONTRIBUTION_STATUSES)}")
        return v


class RequestWithdrawalRequest(BaseModel):
    reason_category: str | None = None
    notes: str | None = None

    @field_validator("reason_category")
    @classmethod
    def valid_reason(cls, v: str | None) -> str | None:
        if v is not None and v not in _WITHDRAWAL_REASONS:
            raise ValueError(f"reason_category must be one of {sorted(_WITHDRAWAL_REASONS)}")
        return v


class WithdrawalDetail(BaseModel):
    id: str
    contribution_id: str
    requested_at: str
    reason_category: str | None
    containment_status: str
    stewardship_decision: str | None
    completed_at: str | None
    notes: str | None
    dependency_count: int


class RecordWithdrawalDecisionRequest(BaseModel):
    stewardship_decision: str
    containment_status: str
    notes: str | None = None

    @field_validator("stewardship_decision")
    @classmethod
    def valid_decision(cls, v: str) -> str:
        if v not in _STEWARDSHIP_DECISIONS:
            raise ValueError(f"stewardship_decision must be one of {sorted(_STEWARDSHIP_DECISIONS)}")
        return v

    @field_validator("containment_status")
    @classmethod
    def valid_containment(cls, v: str) -> str:
        allowed = {"PENDING", "CONTAINED", "PARTIALLY_CONTAINED", "FAILED"}
        if v not in allowed:
            raise ValueError(f"containment_status must be one of {sorted(allowed)}")
        return v


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@router.post("/api/v1/contributions/{contribution_id}/reviews", status_code=201)
async def submit_review(
    contribution_id: UUID,
    body: SubmitReviewRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, Any]:
    role = await policy.require_review(db, actor, contribution_id)

    row = (await db.execute(
        text("""
            INSERT INTO bso.review (contribution_id, reviewer_role, outcome, rationale, reviewer_actor_id)
            VALUES (CAST(:cid AS uuid), :role, :outcome, :rationale, CAST(:actor AS uuid))
            RETURNING id::text, reviewed_at::text
        """),
        {
            "cid": str(contribution_id),
            "role": role,
            "outcome": body.outcome,
            "rationale": body.rationale,
            "actor": str(actor.id),
        },
    )).fetchone()

    # Mirror the outcome into contribution.review_state where it maps
    _outcome_to_state = {
        "ACCEPTED": "REVIEWED",
        "NEEDS_REVISION": "UNDER_REVIEW",
        "REJECTED": "REVIEWED",
        "DISPUTED": "DISPUTED",
        "RESTRICTED": "UNDER_REVIEW",
    }
    new_state = _outcome_to_state.get(body.outcome, "UNDER_REVIEW")
    await db.execute(
        text("""
            UPDATE bso.contribution
               SET review_state = CAST(:state AS bso.review_state)
             WHERE id = CAST(:cid AS uuid)
        """),
        {"state": new_state, "cid": str(contribution_id)},
    )

    return {"review_id": row.id, "reviewed_at": row.reviewed_at}


# ---------------------------------------------------------------------------
# GET /api/v1/contributions/{id}/reviews
# ---------------------------------------------------------------------------

@router.get("/api/v1/contributions/{contribution_id}/reviews")
async def list_reviews(
    contribution_id: UUID,
    db: DbDep,
    actor: OptionalActorDep,
    page: PageDep,
) -> list[ReviewSummary]:
    await policy.require_contribution(db, actor, contribution_id)

    rows = (await db.execute(
        text("""
            SELECT id, reviewer_role, outcome, rationale, reviewed_at::text
            FROM bso.review
            WHERE contribution_id = CAST(:cid AS uuid)
            ORDER BY reviewed_at, id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "cid": str(contribution_id)},
    )).fetchall()

    return [
        ReviewSummary(
            id=str(r.id),
            reviewer_role=r.reviewer_role,
            outcome=r.outcome,
            rationale=r.rationale,
            reviewed_at=r.reviewed_at,
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# PATCH /api/v1/contributions/{id}/status
# ---------------------------------------------------------------------------

@router.patch("/api/v1/contributions/{contribution_id}/status", status_code=200)
async def update_contribution_status(
    contribution_id: UUID,
    body: UpdateContributionStatusRequest,
    db: DbDep,
    actor: StewardDep,
) -> dict[str, str]:
    await policy.require_steward(db, actor)
    await policy.require_contribution(db, actor, contribution_id, lock=True)
    st = (await db.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).scalar_one()
    if st == "WITHDRAWN" and body.status != "WITHDRAWN":  # withdrawal is final: nothing resurrects withdrawn content
        raise HTTPException(status_code=409, detail="A withdrawn contribution cannot change status")

    await db.execute(
        text("""
            UPDATE bso.contribution
               SET status = :status
             WHERE id = CAST(:cid AS uuid)
        """),
        {"status": body.status, "cid": str(contribution_id)},
    )
    return {"status": body.status}


# ---------------------------------------------------------------------------
# POST /api/v1/contributions/{id}/withdrawal
# ---------------------------------------------------------------------------

@router.post("/api/v1/contributions/{contribution_id}/withdrawal", status_code=201)
async def request_withdrawal(
    contribution_id: UUID,
    body: RequestWithdrawalRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, Any]:
    # Only the contributor may ask to withdraw their contribution (H2).
    await policy.require_contribution(db, actor, contribution_id, "own", lock=True)
    st = (await db.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).scalar_one()
    if st in ("DRAFT", "WITHDRAWN"):  # a draft is discarded, not withdrawn; a withdrawn contribution cannot come back through a request
        raise HTTPException(status_code=409, detail=f"A {st.lower()} contribution cannot be withdrawn")

    # Prevent duplicate open requests
    existing = (await db.execute(
        text("""
            SELECT id FROM bso.withdrawal_request
            WHERE contribution_id = CAST(:cid AS uuid)
              AND containment_status = 'PENDING'
        """),
        {"cid": str(contribution_id)},
    )).fetchone()
    if existing is not None:
        raise HTTPException(status_code=409, detail="A pending withdrawal request already exists")

    row = (await db.execute(
        text("""
            INSERT INTO bso.withdrawal_request
                (contribution_id, reason_category, notes, requested_by_actor_id)
            VALUES (CAST(:cid AS uuid), :reason, :notes, CAST(:actor AS uuid))
            RETURNING id::text, requested_at::text
        """),
        {
            "cid": str(contribution_id),
            "reason": body.reason_category,
            "notes": body.notes,
            "actor": str(actor.id),
        },
    )).fetchone()

    # Mark the contribution as withdrawal requested
    await db.execute(
        text("""
            UPDATE bso.contribution SET status = 'WITHDRAWAL_REQUESTED'
            WHERE id = CAST(:cid AS uuid)
        """),
        {"cid": str(contribution_id)},
    )

    return {"withdrawal_id": row.id, "requested_at": row.requested_at}


# ---------------------------------------------------------------------------
# GET /api/v1/withdrawals/{id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/withdrawals/{withdrawal_id}", response_model=WithdrawalDetail)
async def get_withdrawal(withdrawal_id: UUID, db: DbDep, actor: OptionalActorDep) -> WithdrawalDetail:
    row = (await db.execute(
        text("""
            SELECT id, contribution_id, requested_at::text, reason_category,
                   containment_status, stewardship_decision, completed_at::text, notes
            FROM bso.withdrawal_request
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(withdrawal_id)},
    )).fetchone()
    if row is None:
        raise policy.not_found()
    # The request's reason and notes are for the contribution's owner and stewards only; every
    # other caller gets the same 404 as a missing id, even once the contribution is visible again.
    await policy.require_contribution(db, actor, row.contribution_id)
    is_owner = actor is not None and (await db.execute(
        text("SELECT 1 FROM bso.contribution WHERE id = CAST(:c AS uuid) AND owner_actor_id = CAST(:a AS uuid)"),
        {"c": str(row.contribution_id), "a": str(actor.id)},
    )).first() is not None
    if not (is_owner or (actor is not None and actor.is_global_steward)):
        raise policy.not_found()

    # Count governance dependencies on this contribution
    dep_row = (await db.execute(
        text("""
            SELECT COUNT(*) AS cnt
            FROM bso.governance_dependency
            WHERE source_type = 'contribution' AND source_id = CAST(:cid AS uuid)
        """),
        {"cid": str(row.contribution_id)},
    )).fetchone()

    return WithdrawalDetail(
        id=str(row.id),
        contribution_id=str(row.contribution_id),
        requested_at=row.requested_at,
        reason_category=row.reason_category,
        containment_status=row.containment_status,
        stewardship_decision=row.stewardship_decision,
        completed_at=row.completed_at,
        notes=row.notes,
        dependency_count=dep_row.cnt,
    )


# ---------------------------------------------------------------------------
# PATCH /api/v1/withdrawals/{id}
# ---------------------------------------------------------------------------

@router.patch("/api/v1/withdrawals/{withdrawal_id}", status_code=200)
async def record_withdrawal_decision(
    withdrawal_id: UUID,
    body: RecordWithdrawalDecisionRequest,
    db: DbDep,
    actor: StewardDep,
) -> dict[str, Any]:
    await policy.require_steward(db, actor)
    row = (await db.execute(
        text("SELECT id, contribution_id FROM bso.withdrawal_request WHERE id = CAST(:id AS uuid) FOR UPDATE"),
        {"id": str(withdrawal_id)},
    )).fetchone()
    if row is None:
        raise policy.not_found()
    await policy.require_contribution(db, actor, row.contribution_id, lock=True)

    from datetime import datetime
    completed_at = datetime.now(UTC) if body.containment_status in {"CONTAINED", "FAILED"} else None

    await db.execute(
        text("""
            UPDATE bso.withdrawal_request
               SET stewardship_decision = :decision,
                   decided_by_actor_id = CAST(:decider AS uuid),
                   containment_status   = :containment,
                   notes                = COALESCE(:notes, notes),
                   completed_at         = :completed_at
             WHERE id = CAST(:wid AS uuid)
        """),
        {
            "decision": body.stewardship_decision,
            "containment": body.containment_status,
            "notes": body.notes,
            "completed_at": completed_at,
            "wid": str(withdrawal_id),
            "decider": str(actor.id),
        },
    )

    # Update contribution status to match decision
    _decision_to_status = {
        "REDACT": "PARTIALLY_WITHDRAWN",
        "RESTRICT": "RESTRICTED",
        "DELETE": "WITHDRAWN",
        "DEFER": "WITHDRAWAL_REQUESTED",
        "REJECT_REQUEST": "SUBMITTED",
    }
    new_status = _decision_to_status.get(body.stewardship_decision)
    if new_status:
        await db.execute(
            text("UPDATE bso.contribution SET status = :status WHERE id = CAST(:cid AS uuid)"),
            {"status": new_status, "cid": str(row.contribution_id)},
        )

    return {
        "withdrawal_id": str(withdrawal_id),
        "stewardship_decision": body.stewardship_decision,
        "containment_status": body.containment_status,
    }

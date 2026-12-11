"""contributor-reviewer dialogue, steward-managed reviewer assignment, my-contributions and review queue.

Dialogue is visible only to the contribution's owner, an actively assigned reviewer of its investigation
and a global steward. Author role is derived server-side (never from the request). Messages are append-only.
A reply never changes review state: review outcomes stay in bso.review (epistemic class and review state
are independent, and conversation is not a verdict).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from bso import policy
from bso.auth import ActorDep
from bso.db.session import DbDep

router = APIRouter(tags=["review-dialogue"])


async def _dialogue_role(db: Any, actor: Any, contribution_id: UUID) -> str:
    """CONTRIBUTOR / REVIEWER / STEWARD for a participant; 404 when the contribution is not visible, 403 for other readers."""
    inv = await policy.require_contribution(db, actor, contribution_id)
    owner = (await db.execute(text("SELECT owner_actor_id FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).scalar_one()
    if owner == actor.id:
        return "CONTRIBUTOR"
    try:
        await policy.reviewer_role(db, actor, inv)
        return "REVIEWER"
    except HTTPException:
        pass
    await policy.require_steward(db, actor)  # raises 403
    return "STEWARD"


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str = Field(min_length=1, max_length=4000)


@router.get("/api/v1/contributions/{contribution_id}/dialogue")
async def list_dialogue(contribution_id: UUID, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    role = await _dialogue_role(db, actor, contribution_id)
    rows = (await db.execute(text("""
        SELECT m.id::text AS id, m.author_role, m.body, m.created_at, (m.author_actor_id = CAST(:a AS uuid)) AS mine
        FROM bso.review_message m WHERE m.contribution_id = CAST(:c AS uuid) ORDER BY m.created_at, m.id"""),
        {"c": str(contribution_id), "a": str(actor.id)})).fetchall()
    return {"your_role": role, "messages": [{**dict(r._mapping), "created_at": r.created_at.isoformat()} for r in rows]}


@router.post("/api/v1/contributions/{contribution_id}/dialogue", status_code=201)
async def post_message(contribution_id: UUID, body: MessageIn, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    role = await _dialogue_role(db, actor, contribution_id)
    st = (await db.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:c AS uuid) FOR UPDATE"), {"c": str(contribution_id)})).scalar_one()
    if st in ("DRAFT", "WITHDRAWN", "PARTIALLY_WITHDRAWN"):
        raise HTTPException(status_code=409, detail="This contribution is not open for dialogue")
    if not body.body.strip():
        raise HTTPException(status_code=422, detail="Write a message first")
    r = (await db.execute(text("""INSERT INTO bso.review_message (contribution_id, author_actor_id, author_role, body)
        VALUES (CAST(:c AS uuid), CAST(:a AS uuid), :r, :b) RETURNING id::text"""),
        {"c": str(contribution_id), "a": str(actor.id), "r": role, "b": body.body.strip()})).one()
    return {"message_id": r.id, "author_role": role}


# ---- steward-managed, investigation-scoped reviewer assignment -------------------------------------

class AssignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor_id: UUID
    reviewer_role: str = Field(min_length=1, max_length=100)
    valid_until: datetime | None = None


@router.post("/api/v1/investigations/{investigation_id}/reviewer-assignments", status_code=201)
async def assign_reviewer(investigation_id: UUID, body: AssignIn, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_steward(db, actor)
    await policy.require_investigation(db, actor, investigation_id)
    owner = (await db.execute(text("SELECT owner_actor_id FROM bso.investigation WHERE id = CAST(:i AS uuid)"), {"i": str(investigation_id)})).scalar_one()
    if owner == body.actor_id:
        raise HTTPException(status_code=422, detail="An investigation's owner cannot be its reviewer")
    if body.valid_until is not None and body.valid_until <= datetime.now(UTC):
        raise HTTPException(status_code=422, detail="valid_until must be in the future")
    exists = (await db.execute(text("SELECT 1 FROM bso.actor WHERE id = CAST(:a AS uuid) AND status = 'ACTIVE'"), {"a": str(body.actor_id)})).first()
    if exists is None:
        raise HTTPException(status_code=422, detail="Unknown or inactive person")
    dup = (await db.execute(text("SELECT 1 FROM bso.reviewer_assignment WHERE investigation_id = CAST(:i AS uuid) AND actor_id = CAST(:a AS uuid) AND revoked_at IS NULL"),
                            {"i": str(investigation_id), "a": str(body.actor_id)})).first()
    if dup is not None:
        raise HTTPException(status_code=409, detail="Already assigned")
    r = (await db.execute(text("""INSERT INTO bso.reviewer_assignment (actor_id, investigation_id, reviewer_role, assigned_by_actor_id, valid_until)
        VALUES (CAST(:a AS uuid), CAST(:i AS uuid), :r, CAST(:by AS uuid), :u) RETURNING id::text"""),
        {"a": str(body.actor_id), "i": str(investigation_id), "r": body.reviewer_role.strip(), "by": str(actor.id), "u": body.valid_until})).one()
    return {"assignment_id": r.id}


@router.delete("/api/v1/reviewer-assignments/{assignment_id}", status_code=204)
async def revoke_reviewer(assignment_id: UUID, db: DbDep, actor: ActorDep) -> None:
    await policy.require_steward(db, actor)
    inv = (await db.execute(text("SELECT investigation_id FROM bso.reviewer_assignment WHERE id = CAST(:a AS uuid)"), {"a": str(assignment_id)})).scalar_one_or_none()
    if inv is None:
        raise policy.not_found()
    await policy.require_investigation(db, actor, inv, lock=True)  # a review in flight cannot commit after the revoke
    n = (await db.execute(text("UPDATE bso.reviewer_assignment SET revoked_at = now() WHERE id = CAST(:a AS uuid) AND revoked_at IS NULL RETURNING id"), {"a": str(assignment_id)})).first()
    if n is None:
        raise policy.not_found()


# ---- lists for the review screens -----------------------------------------------------------------------------

_SNIPPET = "left(COALESCE(c.content->>'account', c.content->>'text', ''), 160)"


@router.get("/api/v1/me/contributions")
async def my_contributions(db: DbDep, actor: ActorDep) -> list[dict[str, Any]]:
    """The caller's own submitted contributions (drafts are listed by /me/contribution-drafts)."""
    rows = (await db.execute(text(f"""
        SELECT c.id::text AS id, c.investigation_id::text AS investigation_id, i.title AS investigation_title, c.contribution_type, c.epistemic_class::text AS epistemic_class,
               c.review_state::text AS review_state, c.status, {_SNIPPET} AS snippet, c.created_at,
               (SELECT outcome FROM bso.review r WHERE r.contribution_id = c.id ORDER BY reviewed_at DESC, id DESC LIMIT 1) AS latest_outcome,
               (SELECT count(*) FROM bso.review_message m WHERE m.contribution_id = c.id) AS messages
        FROM bso.contribution c JOIN bso.investigation i ON i.id = c.investigation_id
        WHERE c.owner_actor_id = CAST(:a AS uuid) AND c.status <> 'DRAFT' ORDER BY c.created_at DESC LIMIT 100"""), {"a": str(actor.id)})).fetchall()
    return [{**dict(r._mapping), "created_at": r.created_at.isoformat()} for r in rows]


@router.get("/api/v1/review/queue")
async def review_queue(db: DbDep, actor: ActorDep) -> list[dict[str, Any]]:
    """Contributions awaiting review inside the caller's active reviewer assignments (never their own). A steward without an assignment sees none: stewardship is not review."""
    rows = (await db.execute(text(f"""
        SELECT c.id::text AS id, c.investigation_id::text AS investigation_id, i.title AS investigation_title, c.contribution_type, c.epistemic_class::text AS epistemic_class,
               c.status, {_SNIPPET} AS snippet, c.created_at, ra.reviewer_role
        FROM bso.contribution c JOIN bso.investigation i ON i.id = c.investigation_id
        JOIN bso.reviewer_assignment ra ON ra.investigation_id = c.investigation_id AND ra.actor_id = CAST(:a AS uuid)
             AND ra.revoked_at IS NULL AND ra.valid_from <= now() AND (ra.valid_until IS NULL OR ra.valid_until > now())
        WHERE c.owner_actor_id <> CAST(:a AS uuid) AND c.status IN ('SUBMITTED', 'UNDER_REVIEW', 'NEEDS_REVISION')
          AND {policy.contribution_visible("c")} ORDER BY c.created_at LIMIT 100"""), {**policy.params(actor), "a": str(actor.id)})).fetchall()
    return [{**dict(r._mapping), "created_at": r.created_at.isoformat()} for r in rows]

"""M11: browse visible proposals, join/leave as a collaborator, append-only discussion.

Everything follows the proposal's investigation visibility (a proposal in a hidden investigation does not
exist for the caller). Joining adds no write authority: a collaborator can discuss, not edit the
proposal or the investigation. Accepting a proposal does not mean fieldwork happened.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from bso import policy
from bso.admission import PageDep
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep

router = APIRouter(tags=["proposal-collaboration"])
THEMES = {"SOUND_SENSING", "ECOLOGY", "WATER_QUALITY", "COMMUNITY", "OTHER"}


@router.get("/api/v1/proposals")
async def browse(db: DbDep, actor: OptionalActorDep, page: PageDep, theme: str | None = None) -> list[dict[str, Any]]:
    """Proposals in investigations the caller can see, with collaborator and discussion counts."""
    if theme is not None and theme not in THEMES:
        raise HTTPException(status_code=422, detail=f"theme must be one of {sorted(THEMES)}")
    rows = (await db.execute(text(f"""
        SELECT p.id::text AS id, p.investigation_id::text AS investigation_id, i.title AS investigation_title, p.question, p.status,
               p.proposed_method->>'theme' AS theme, p.created_at::text AS created_at,
               (SELECT count(*) FROM bso.proposal_participant x WHERE x.proposal_id = p.id AND x.left_at IS NULL) AS collaborators,
               (SELECT count(*) FROM bso.proposal_comment c WHERE c.proposal_id = p.id) AS discussions,
               EXISTS (SELECT 1 FROM bso.proposal_participant x WHERE x.proposal_id = p.id AND x.left_at IS NULL AND x.actor_id = CAST(:p_actor AS uuid)) AS joined
        FROM bso.observation_proposal p JOIN bso.investigation i ON i.id = p.investigation_id
        WHERE {policy.investigation_visible("i")} AND (CAST(:theme AS text) IS NULL OR p.proposed_method->>'theme' = CAST(:theme AS text))
        ORDER BY p.created_at DESC, p.id LIMIT :page_limit OFFSET :page_offset"""),
        {**policy.params(actor), **page.params(), "theme": theme})).fetchall()
    return [dict(r._mapping) for r in rows]


async def _joined(db: Any, actor: Any, proposal_id: UUID) -> bool:
    return bool((await db.execute(text("SELECT 1 FROM bso.proposal_participant WHERE proposal_id = CAST(:p AS uuid) AND actor_id = CAST(:a AS uuid) AND left_at IS NULL"),
                                  {"p": str(proposal_id), "a": str(actor.id)})).first())


@router.post("/api/v1/proposals/{proposal_id}/join", status_code=201)
async def join(proposal_id: UUID, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_child(db, actor, "observation_proposal", proposal_id, lock=False)
    if await _joined(db, actor, proposal_id):
        raise HTTPException(status_code=409, detail="You are already a collaborator")
    await db.execute(text("INSERT INTO bso.proposal_participant (proposal_id, actor_id) VALUES (CAST(:p AS uuid), CAST(:a AS uuid))"), {"p": str(proposal_id), "a": str(actor.id)})
    return {"joined": True}


@router.delete("/api/v1/proposals/{proposal_id}/join", status_code=204)
async def leave(proposal_id: UUID, db: DbDep, actor: ActorDep) -> None:
    await policy.require_child(db, actor, "observation_proposal", proposal_id)
    await db.execute(text("UPDATE bso.proposal_participant SET left_at = now() WHERE proposal_id = CAST(:p AS uuid) AND actor_id = CAST(:a AS uuid) AND left_at IS NULL"), {"p": str(proposal_id), "a": str(actor.id)})


class CommentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str = Field(min_length=1, max_length=4000)


@router.get("/api/v1/proposals/{proposal_id}/discussion")
async def discussion(proposal_id: UUID, db: DbDep, actor: OptionalActorDep, page: PageDep) -> dict[str, Any]:
    await policy.require_child(db, actor, "observation_proposal", proposal_id)
    rows = (await db.execute(text("""
        SELECT c.id::text AS id, a.display_name AS author, c.body, c.created_at::text AS created_at
        FROM bso.proposal_comment c JOIN bso.actor a ON a.id = c.author_actor_id
        WHERE c.proposal_id = CAST(:p AS uuid) ORDER BY c.created_at, c.id LIMIT :page_limit OFFSET :page_offset"""), {**page.params(), "p": str(proposal_id)})).fetchall()
    collab = (await db.execute(text("SELECT count(*) FROM bso.proposal_participant WHERE proposal_id = CAST(:p AS uuid) AND left_at IS NULL"), {"p": str(proposal_id)})).scalar_one()
    return {"collaborators": collab, "joined": bool(actor) and await _joined(db, actor, proposal_id), "messages": [dict(r._mapping) for r in rows]}


@router.post("/api/v1/proposals/{proposal_id}/discussion", status_code=201)
async def comment(proposal_id: UUID, body: CommentIn, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_child(db, actor, "observation_proposal", proposal_id)
    if not body.body.strip():
        raise HTTPException(status_code=422, detail="Write a message first")
    if not await _joined(db, actor, proposal_id):
        try:
            await policy.require_child(db, actor, "observation_proposal", proposal_id, "write")
        except HTTPException as exc:
            raise HTTPException(status_code=403, detail="Join the proposal to take part in its discussion") from exc
    r = (await db.execute(text("INSERT INTO bso.proposal_comment (proposal_id, author_actor_id, body) VALUES (CAST(:p AS uuid), CAST(:a AS uuid), :b) RETURNING id::text"),
                          {"p": str(proposal_id), "a": str(actor.id), "b": body.body.strip()})).one()
    return {"message_id": r.id}

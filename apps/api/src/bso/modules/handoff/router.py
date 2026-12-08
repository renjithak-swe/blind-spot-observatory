"""Handoff routes — /api/v1/handoff (M03-S2). Lifecycle and binding rules: bso/handoff.py.

  POST   /api/v1/handoff        guest: create, or update with the current revision (409 otherwise)
  GET    /api/v1/handoff        the live draft for this browser (a BOUND draft only to its account)
  DELETE /api/v1/handoff        discard
  POST   /api/v1/handoff/claim  signed in: explicit, one-time restore of the revision the user saw
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from bso import admission, handoff
from bso.auth import ActorDep, OptionalActorDep
from bso.config import settings
from bso.db.session import DbDep

router = APIRouter(prefix="/api/v1/handoff", tags=["handoff"])

_limit = admission.peer_rate_limit(
    "handoff", lambda: admission.Limit(settings.handoff_per_minute, settings.handoff_per_minute))


class DraftRequest(BaseModel):
    geometry: dict[str, Any]
    label: str = Field(..., min_length=1, max_length=200)
    region: str = Field("", max_length=200)
    revision: int | None = Field(None, ge=1)  # required to update an existing draft

    @field_validator("geometry")
    @classmethod
    def admissible(cls, v: dict[str, Any]) -> dict[str, Any]:
        return admission.validate_aoi(v, polygonal=True)


class ClaimRequest(BaseModel):
    revision: int = Field(..., ge=1)


class Draft(BaseModel):
    geometry: dict[str, Any]
    label: str
    region: str
    revision: int
    status: str
    expires_at: datetime


def _draft(row: Any) -> Draft:
    return Draft(geometry=row.geometry, label=row.label, region=row.region, revision=row.revision,
                 status=row.status, expires_at=row.expires_at)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.post("", status_code=200, dependencies=[_limit])
async def save_draft(body: DraftRequest, request: Request, response: Response, db: DbDep,
                     actor: OptionalActorDep) -> dict[str, int]:
    _no_store(response)
    if not handoff.same_origin(request):
        raise HTTPException(status_code=403, detail="Origin check failed")
    if actor is not None:
        raise HTTPException(status_code=409, detail="Already signed in; no handoff is needed")
    token = handoff.token_of(request)
    row = await handoff.current(db, token) if token else None
    if row is None:
        token, revision = await handoff.create(db, body.geometry, body.label, body.region)
        handoff.set_cookie(response, token)
        return {"revision": revision}
    if row.status != "PENDING" or body.revision != row.revision:  # compare-and-set (another tab won)
        raise HTTPException(status_code=409, detail={"message": "The saved area changed in another tab",
                                                     "current": _draft(row).model_dump(mode="json")})
    await db.execute(text("""UPDATE bso.handoff_draft SET geometry = CAST(:g AS jsonb), label = :l, region = :r,
        revision = revision + 1 WHERE id = :id"""), {"g": handoff.to_json(body.geometry), "l": body.label,
                                                      "r": body.region, "id": row.id})
    return {"revision": row.revision + 1}


@router.get("")
async def get_draft(request: Request, response: Response, db: DbDep, actor: OptionalActorDep) -> Draft:
    _no_store(response)
    token = handoff.token_of(request)
    row = await handoff.current(db, token) if token else None
    if row is None:
        raise HTTPException(status_code=404, detail="No area is waiting")
    if row.status == "BOUND" and (actor is None or row.bound_actor_id != actor.id):
        await handoff.discard(db, token)  # wrong account on this browser: never restore
        handoff.clear_cookie(response)
        raise HTTPException(status_code=404, detail="No area is waiting")
    return _draft(row)


@router.delete("", status_code=204)
async def discard_draft(request: Request, response: Response, db: DbDep) -> None:
    _no_store(response)
    if not handoff.same_origin(request):
        raise HTTPException(status_code=403, detail="Origin check failed")
    await handoff.discard(db, handoff.token_of(request))
    handoff.clear_cookie(response)


@router.post("/claim")
async def claim(body: ClaimRequest, request: Request, response: Response, db: DbDep, actor: ActorDep) -> Draft:
    _no_store(response)
    token = handoff.token_of(request)
    row = await handoff.current(db, token) if token else None
    if row is None or row.status != "BOUND" or row.bound_actor_id != actor.id:
        if row is not None:
            await handoff.discard(db, token)
        handoff.clear_cookie(response)
        raise HTTPException(status_code=404, detail="No area is waiting")
    if row.revision != body.revision:
        raise HTTPException(status_code=409, detail={"message": "The saved area changed in another tab",
                                                     "current": _draft(row).model_dump(mode="json")})
    await db.execute(text("UPDATE bso.handoff_draft SET status = 'CLAIMED' WHERE id = :id"), {"id": row.id})
    handoff.clear_cookie(response)
    return _draft(row)

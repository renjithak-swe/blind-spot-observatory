"""Guest -> signed-in handoff (M03-S2, T31): explicit, one-time, short-lived.

A guest who chooses "sign in to analyse this area" leaves a draft (canonical AOI, label) on the
server, referenced only by an HttpOnly cookie, never by a URL. The draft lives 15 minutes from
creation and is never extended.

  PENDING  created by a guest; updates need the current revision (compare-and-set, multi-tab)
  BOUND    the sign-in started from the handoff finished; only that account may claim it
  CLAIMED  restored once, by explicit choice; nothing is created automatically
  DISCARDED cancelled, signed out, or a different sign-in on this browser

Binding is to the sign-in attempt, not to "whoever signs in next": a guest who abandons the
provider page leaves a draft that another person's ordinary sign-in on the same browser discards.
"""

from __future__ import annotations

import json
import secrets
from datetime import timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bso import sessions
from bso.config import settings

TTL = timedelta(minutes=15)
MAX_AGE = int(TTL.total_seconds())
MAX_LIVE_DRAFTS = 5000


def cookie_name() -> str:
    return "__Host-bso_handoff" if settings.session_cookie_secure else "bso_handoff"


def token_of(request: Request) -> str | None:
    value = request.cookies.get(cookie_name())
    return value if value and len(value) <= 128 else None


def set_cookie(response: Response, value: str) -> None:
    sessions.set_cookie(response, cookie_name(), value, MAX_AGE)


def clear_cookie(response: Response) -> None:
    sessions.clear_cookie(response, cookie_name())


def same_origin(request: Request) -> bool:
    """Guests have no CSRF token: refuse cross-site writes by Origin / Fetch metadata. A client
    sending neither header is not a browser and so carries no victim's cookies."""
    origin = request.headers.get("origin")
    if origin is not None:
        return origin == settings.public_base_url
    site = request.headers.get("sec-fetch-site")
    return site is None or site in ("same-origin", "none")


async def current(s: AsyncSession, token: str) -> Any:
    """The live (unexpired, PENDING or BOUND) draft for this cookie, or None."""
    return (await s.execute(text("""
        SELECT id, geometry, label, region, revision, status, bound_actor_id, expires_at
        FROM bso.handoff_draft
        WHERE token_hash = :h AND status IN ('PENDING', 'BOUND') AND expires_at > now()
        FOR UPDATE
    """), {"h": sessions.digest(token)})).first()


async def create(s: AsyncSession, geometry: dict[str, Any], label: str, region: str) -> tuple[str, int]:
    await s.execute(text("DELETE FROM bso.handoff_draft WHERE expires_at < now()"))  # purge as we go
    live = (await s.execute(text("SELECT count(*) FROM bso.handoff_draft WHERE expires_at >= now()"))).scalar_one()
    if live >= MAX_LIVE_DRAFTS:  # guests are anonymous: bound what they can hold in the database at once
        raise HTTPException(status_code=503, detail="Saving is busy; try again in a few minutes", headers={"Retry-After": "300"})
    token = secrets.token_urlsafe(32)
    await s.execute(text("""
        INSERT INTO bso.handoff_draft (token_hash, geometry, label, region, expires_at)
        VALUES (:h, CAST(:g AS jsonb), :l, :r, now() + make_interval(secs => :ttl))
    """), {"h": sessions.digest(token), "g": to_json(geometry), "l": label, "r": region,
           "ttl": TTL.total_seconds()})
    return token, 1


async def discard(s: AsyncSession, token: str | None) -> None:
    if token:
        await s.execute(text("""UPDATE bso.handoff_draft SET status = 'DISCARDED'
            WHERE token_hash = :h AND status IN ('PENDING', 'BOUND')"""), {"h": sessions.digest(token)})


async def mark_login(s: AsyncSession, token: str | None, state: str, from_handoff: bool) -> None:
    """A sign-in is starting: remember its state if it was started from the handoff, otherwise
    this browser is starting an unrelated sign-in and the draft goes."""
    if not token:
        return
    if not from_handoff:
        await discard(s, token)
        return
    await s.execute(text("""UPDATE bso.handoff_draft SET login_state_hash = :st
        WHERE token_hash = :h AND status = 'PENDING' AND expires_at > now()"""),
                    {"st": sessions.digest(state), "h": sessions.digest(token)})


async def signed_in(s: AsyncSession, token: str | None, actor_id: UUID, *, state: str | None,
                    from_handoff: bool) -> None:
    """A sign-in finished on this browser. Bind the draft to the account only if this is the
    sign-in the handoff started (OIDC: same state; dev seam: started from the handoff page)."""
    if not token:
        return
    if state is not None:
        r = await s.execute(text("""UPDATE bso.handoff_draft SET status = 'BOUND', bound_actor_id = :a
            WHERE token_hash = :h AND status = 'PENDING' AND expires_at > now() AND login_state_hash = :st"""),
                            {"a": actor_id, "h": sessions.digest(token), "st": sessions.digest(state)})
    elif from_handoff:
        r = await s.execute(text("""UPDATE bso.handoff_draft SET status = 'BOUND', bound_actor_id = :a
            WHERE token_hash = :h AND status = 'PENDING' AND expires_at > now()"""),
                            {"a": actor_id, "h": sessions.digest(token)})
    else:
        await discard(s, token)
        return
    if r.rowcount == 0:  # type: ignore[attr-defined]
        await discard(s, token)  # a different sign-in, or nothing live to bind


def to_json(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"))

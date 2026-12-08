"""Authentication seam (M01-S1; A19).

The principal is a verified (issuer, subject). Authority never comes from the token: the
actor, its status and its grants are read from BSO's database on every request.

Two credentials reach `authenticate()`:
- the BFF session cookie (M01-S4; bso/sessions.py), set after an OIDC login (bso/oidc.py) or a
  dev login. State-changing requests on a cookie also need the X-CSRF-Token header.
- a Bearer token: the dev/test issuer's HS256 token (DEV_AUTH_ENABLED, never in production), or an
  OIDC access token for OIDC_API_AUDIENCE. An ID token is never accepted as a Bearer credential.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bso import oidc, sessions
from bso.config import settings
from bso.db.session import async_session_factory

DEV_ISSUER = "bso-dev"
AUDIENCE = "bso-api"
_DEV_USERNAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Actor:
    """An authenticated, ACTIVE actor. Grants are loaded from the database."""

    id: UUID
    display_name: str
    is_global_steward: bool


def _unauthorized() -> HTTPException:
    return HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})


def dev_auth_allowed() -> bool:
    return settings.dev_auth_enabled and settings.bso_env in ("development", "test")


def _accepted_issuers() -> frozenset[str]:
    return frozenset({DEV_ISSUER}) if dev_auth_allowed() else frozenset()


def issue_token(issuer: str, subject: str) -> str:
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode(
        {"iss": issuer, "sub": subject, "aud": AUDIENCE, "exp": expire},
        settings.jwt_secret,
        algorithm="HS256",
    )


async def _verify_token(token: str) -> tuple[str, str]:
    """Return (issuer, subject) of a valid Bearer token: dev HS256 or an OIDC API access token."""
    try:
        alg = jwt.get_unverified_header(token).get("alg")
    except jwt.PyJWTError:
        raise _unauthorized() from None
    if alg in oidc.ALGORITHMS:
        try:
            ident = await oidc.verify_access_token(token)
        except oidc.OidcError:
            raise _unauthorized() from None
        return ident.issuer, ident.subject
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            audience=AUDIENCE,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError:
        raise _unauthorized() from None
    issuer, subject = claims["iss"], claims["sub"]
    if not isinstance(issuer, str) or not isinstance(subject, str) or issuer not in _accepted_issuers():
        raise _unauthorized()
    return issuer, subject


async def load_actor(session: AsyncSession, issuer: str, subject: str) -> Actor | None:
    """The ACTIVE actor linked to (issuer, subject), with its global-steward grant, or None."""
    row = (
        await session.execute(
            text("""
                SELECT a.id, a.display_name,
                       EXISTS (SELECT 1 FROM bso.role_grant g
                               WHERE g.actor_id = a.id AND g.role = 'STEWARD'
                                 AND g.scope_investigation_id IS NULL AND g.revoked_at IS NULL) AS steward
                FROM bso.actor_identity i JOIN bso.actor a ON a.id = i.actor_id
                WHERE i.issuer = CAST(:iss AS text) AND i.subject = CAST(:sub AS text)
                  AND a.status = 'ACTIVE'
            """),
            {"iss": issuer, "sub": subject},
        )
    ).one_or_none()
    return Actor(id=row.id, display_name=row.display_name, is_global_steward=row.steward) if row else None


_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


async def _from_session(request: Request, value: str) -> Actor:
    if request.method not in _SAFE_METHODS:
        # CSRF: a cookie arrives on its own, so a state change must also prove it came from our
        # page (the header) and, when the browser says, from our origin.
        origin = request.headers.get("origin")
        if (origin is not None and origin != settings.public_base_url) or not sessions.csrf_ok(
                value, request.headers.get(sessions.CSRF_HEADER)):
            raise HTTPException(status_code=403, detail="CSRF check failed")
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            found = await sessions.lookup(s, value)
    if found is None:
        raise _unauthorized()
    return Actor(id=found[0], display_name=found[1], is_global_steward=found[2])


async def authenticate(
    request: Request,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Actor:
    if creds is None:
        cookie = request.cookies.get(sessions.cookie_name())
        if cookie:
            return await _from_session(request, cookie)
        raise _unauthorized()
    issuer, subject = await _verify_token(creds.credentials)
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            actor = await load_actor(s, issuer, subject)
    if actor is None:
        raise _unauthorized()
    return actor


async def require_steward(actor: Annotated[Actor, Depends(authenticate)]) -> Actor:
    if not actor.is_global_steward:
        raise HTTPException(status_code=403, detail="Steward role required")
    return actor


async def optional_actor(
    request: Request,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Actor | None:
    """For routes open to guests: None without credentials; invalid credentials still get 401."""
    if creds is None and not request.cookies.get(sessions.cookie_name()):
        return None
    try:
        return await authenticate(request, creds)
    except HTTPException as e:
        # A stale session cookie (expired, revoked, garbage) on a read is a guest, so exploration
        # and tiles keep working; a bad Bearer token or a failed CSRF check still fails.
        if creds is None and e.status_code == 401 and request.method in _SAFE_METHODS:
            return None
        raise


ActorDep = Annotated[Actor, Depends(authenticate)]
OptionalActorDep = Annotated[Actor | None, Depends(optional_actor)]
# Any authenticated ACTIVE actor may contribute; resource-level rules live in bso.policy.
ContributorDep = ActorDep
StewardDep = Annotated[Actor, Depends(require_steward)]


async def provision_dev_actor(session: AsyncSession, username: str) -> None:
    """Create the dev actor and identity on first login; grant STEWARD to DEV_STEWARDS members.

    Idempotent. Only reachable when dev_auth_allowed(). A per-username advisory lock makes
    concurrent first logins create one actor. A steward grant is created at most once per
    actor: once revoked, it stays revoked (revocation is testable).
    """
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtext(CAST(:k AS text)))"), {"k": f"{DEV_ISSUER}:{username}"})
    actor_id = (
        await session.execute(
            text("SELECT actor_id FROM bso.actor_identity WHERE issuer = CAST(:iss AS text) AND subject = CAST(:sub AS text)"),
            {"iss": DEV_ISSUER, "sub": username},
        )
    ).scalar_one_or_none()
    if actor_id is None:
        actor_id = (
            await session.execute(
                text("INSERT INTO bso.actor (display_name) VALUES (CAST(:name AS text)) RETURNING id"),
                {"name": username},
            )
        ).scalar_one()
        await session.execute(
            text("""INSERT INTO bso.actor_identity (actor_id, issuer, subject)
                    VALUES (CAST(:a AS uuid), CAST(:iss AS text), CAST(:sub AS text))
                    """),
            {"a": actor_id, "iss": DEV_ISSUER, "sub": username},
        )
    if username in settings.dev_steward_set:
        await session.execute(
            text("""INSERT INTO bso.role_grant (actor_id, role)
                    SELECT CAST(:a AS uuid), 'STEWARD'
                    WHERE NOT EXISTS (SELECT 1 FROM bso.role_grant WHERE actor_id = CAST(:a AS uuid)
                                      AND role = 'STEWARD' AND scope_investigation_id IS NULL)"""),
            {"a": actor_id},
        )


def _check_dev(username: str) -> None:
    if not dev_auth_allowed():
        raise HTTPException(status_code=404, detail="Not Found")
    if not _DEV_USERNAME.match(username):
        raise HTTPException(status_code=422, detail="username: 1-64 chars, lowercase letters, digits, _ . -")


async def dev_login(username: str) -> dict[str, str]:
    """Dev/test only: a token for `username` from the dev issuer. 404 when dev auth is off."""
    _check_dev(username)
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            await provision_dev_actor(s, username)
    return {"access_token": issue_token(DEV_ISSUER, username), "token_type": "bearer"}


async def dev_session(username: str, previous: str | None) -> str:
    """Dev/test only: a BFF session for `username` (the web app's dev sign-in). Rotates any
    previous session. 404 when dev auth is off."""
    _check_dev(username)
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            await provision_dev_actor(s, username)
            actor = await load_actor(s, DEV_ISSUER, username)
            if actor is None:
                raise _unauthorized()
            if previous:
                await sessions.revoke(s, previous, "ROTATED")
            return await sessions.create(s, actor.id, DEV_ISSUER)


async def oidc_actor(session: AsyncSession, identity: oidc.Identity) -> UUID | None:
    """The actor for a verified (issuer, subject), created on first login; None if not ACTIVE.

    Identity is the (issuer, subject) pair only: no e-mail, name or profile claim is read, so
    accounts are never linked by e-mail and no role comes from the provider. The display name is
    neutral; public attribution is separate from authentication (owner decision D-F-1)."""
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtext(CAST(:k AS text)))"),
                          {"k": f"{identity.issuer}:{identity.subject}"})
    row = (await session.execute(
        text("""SELECT a.id, a.status FROM bso.actor_identity i JOIN bso.actor a ON a.id = i.actor_id
                WHERE i.issuer = CAST(:iss AS text) AND i.subject = CAST(:sub AS text)"""),
        {"iss": identity.issuer, "sub": identity.subject})).one_or_none()
    if row is not None:
        return row.id if row.status == "ACTIVE" else None
    actor_id: UUID = (await session.execute(
        text("INSERT INTO bso.actor (display_name) VALUES ('Participant') RETURNING id"))).scalar_one()
    await session.execute(
        text("""INSERT INTO bso.actor_identity (actor_id, issuer, subject)
                VALUES (CAST(:a AS uuid), CAST(:iss AS text), CAST(:sub AS text))"""),
        {"a": str(actor_id), "iss": identity.issuer, "sub": identity.subject})
    return actor_id

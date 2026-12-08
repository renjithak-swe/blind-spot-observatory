"""Authentication seam (M01-S1; A19).

The principal is a verified (issuer, subject). Authority never comes from the token: the
actor, its status and its grants are read from BSO's database on every request.

Today the only issuer is the dev/test issuer (username-only, DEV_AUTH_ENABLED, never in
production). The OIDC backend-for-frontend (M01-S4, blocked on IdP selection) replaces
`_verify_token` and `dev_login`; nothing below `authenticate()` changes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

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


def _verify_token(token: str) -> tuple[str, str]:
    """Return (issuer, subject) of a valid token from an accepted issuer."""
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


async def authenticate(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Actor:
    if creds is None:
        raise _unauthorized()
    issuer, subject = _verify_token(creds.credentials)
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
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Actor | None:
    """For routes open to guests: None without credentials; invalid credentials still get 401."""
    return None if creds is None else await authenticate(creds)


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


async def dev_login(username: str) -> dict[str, str]:
    """Dev/test only: a token for `username` from the dev issuer. 404 when dev auth is off."""
    if not dev_auth_allowed():
        raise HTTPException(status_code=404, detail="Not Found")
    if not _DEV_USERNAME.match(username):
        raise HTTPException(status_code=422, detail="username: 1-64 chars, lowercase letters, digits, _ . -")
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            await provision_dev_actor(s, username)
    return {"access_token": issue_token(DEV_ISSUER, username), "token_type": "bearer"}

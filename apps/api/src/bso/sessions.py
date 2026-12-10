"""Server-side browser sessions for the BFF (M01-S4).

The cookie holds a random 256-bit value; the database keeps only its SHA-256. Each request
re-reads the session, the actor's status and its STEWARD grant, so logout, revocation and account
disabling take effect on the next request. The CSRF token is an HMAC of the session value under
the server secret: the SPA reads it from GET /auth/session and sends it in X-CSRF-Token on every
state-changing request; a cross-site page can neither read it nor compute it.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bso.config import settings

CSRF_HEADER = "X-CSRF-Token"
_LAST_SEEN_STEP = timedelta(seconds=60)
_LOGIN_TTL = timedelta(minutes=10)


def cookie_name() -> str:
    # __Host- binds the cookie to this exact origin (Secure, Path=/, no Domain).
    return "__Host-bso_session" if settings.session_cookie_secure else "bso_session"


def login_cookie_name() -> str:
    return "__Host-bso_login" if settings.session_cookie_secure else "bso_login"


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


def csrf_token(session_value: str) -> str:
    # A key of its own, derived from the secret: the dev token signing key is never used as the CSRF key too.
    key = hashlib.sha256(b"bso-csrf-key-v1:" + settings.jwt_secret.encode()).digest()
    return hmac.new(key, b"csrf:" + session_value.encode(), hashlib.sha256).hexdigest()


def csrf_ok(session_value: str, presented: str | None) -> bool:
    return presented is not None and same(csrf_token(session_value), presented)


def same(a: str, b: str) -> bool:
    """Constant-time equality that also takes non-ASCII input (str compare_digest raises on it)."""
    return hmac.compare_digest(a.encode(), b.encode())


def set_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    # Lax: sent on the top-level navigation back from the provider, never on cross-site subrequests.
    response.set_cookie(name, value, max_age=max_age, path="/", secure=settings.session_cookie_secure,
                        httponly=True, samesite="lax")


def clear_cookie(response: Response, name: str) -> None:
    response.delete_cookie(name, path="/", secure=settings.session_cookie_secure, httponly=True, samesite="lax")


async def create(session: AsyncSession, actor_id: UUID, issuer: str) -> str:
    value = secrets.token_urlsafe(32)
    await session.execute(
        text("""INSERT INTO bso.auth_session (token_hash, actor_id, issuer, expires_at)
                VALUES (:h, CAST(:a AS uuid), CAST(:iss AS text), CAST(:exp AS timestamptz))"""),
        {"h": digest(value), "a": str(actor_id), "iss": issuer,
         "exp": datetime.now(UTC) + timedelta(hours=settings.session_absolute_hours)},
    )
    return value


async def revoke(session: AsyncSession, value: str, reason: str) -> None:
    await session.execute(
        text("""UPDATE bso.auth_session SET revoked_at = now(), revoked_reason = CAST(:r AS text)
                WHERE token_hash = :h AND revoked_at IS NULL"""),
        {"h": digest(value), "r": reason},
    )


async def revoke_all(session: AsyncSession, actor_id: UUID, reason: str) -> int:
    result = await session.execute(
        text("""UPDATE bso.auth_session SET revoked_at = now(), revoked_reason = CAST(:r AS text)
                WHERE actor_id = CAST(:a AS uuid) AND revoked_at IS NULL"""),
        {"a": str(actor_id), "r": reason},
    )
    return int(result.rowcount or 0)  # type: ignore[attr-defined]


async def lookup(session: AsyncSession, value: str) -> tuple[UUID, str, bool] | None:
    """(actor id, display name, global steward) for a live session of an ACTIVE actor, else None."""
    row = (
        await session.execute(
            text("""
                SELECT s.id AS sid, s.last_seen_at, a.id, a.display_name,
                       EXISTS (SELECT 1 FROM bso.role_grant g
                               WHERE g.actor_id = a.id AND g.role = 'STEWARD'
                                 AND g.scope_investigation_id IS NULL AND g.revoked_at IS NULL) AS steward
                FROM bso.auth_session s JOIN bso.actor a ON a.id = s.actor_id
                WHERE s.token_hash = :h AND s.revoked_at IS NULL AND s.expires_at > now()
                  AND s.last_seen_at > now() - make_interval(mins => CAST(:idle AS int))
                  AND a.status = 'ACTIVE'
            """),
            {"h": digest(value), "idle": settings.session_idle_minutes},
        )
    ).one_or_none()
    if row is None:
        return None
    if datetime.now(UTC) - row.last_seen_at > _LAST_SEEN_STEP:
        await session.execute(text("UPDATE bso.auth_session SET last_seen_at = now() WHERE id = :i"), {"i": row.sid})
    return row.id, row.display_name, row.steward


async def save_login(session: AsyncSession, state: str, nonce: str, code_verifier: str, return_to: str) -> None:
    await session.execute(text("DELETE FROM bso.oidc_login_transaction WHERE expires_at < now()"))
    await session.execute(
        text("""INSERT INTO bso.oidc_login_transaction (state_hash, nonce, code_verifier, return_to, expires_at)
                VALUES (:h, CAST(:n AS text), CAST(:v AS text), CAST(:r AS text), CAST(:e AS timestamptz))"""),
        {"h": digest(state), "n": nonce, "v": code_verifier, "r": return_to, "e": datetime.now(UTC) + _LOGIN_TTL},
    )


async def take_login(session: AsyncSession, state: str) -> tuple[str, str, str] | None:
    """(nonce, code_verifier, return_to) of an unexpired login, consumed: a state works once."""
    row = (
        await session.execute(
            text("""DELETE FROM bso.oidc_login_transaction WHERE state_hash = :h
                    RETURNING nonce, code_verifier, return_to, expires_at > now() AS live"""),
            {"h": digest(state)},
        )
    ).one_or_none()
    return (row.nonce, row.code_verifier, row.return_to) if row is not None and row.live else None


LOGIN_MAX_AGE = int(_LOGIN_TTL.total_seconds())


def safe_return_to(value: str | None) -> str:
    """Only a same-origin absolute path. Anything else (schemes, //host, backslashes,
    control characters, over-long values) becomes "/"."""
    if not value or len(value) > 512 or not value.startswith("/") or value.startswith("//"):
        return "/"
    if "\\" in value or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in value):
        return "/"
    if value.startswith("/api/"):
        return "/"  # never bounce into an API endpoint (e.g. back into login)
    return value

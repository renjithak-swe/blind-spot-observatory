"""JWT authentication and FastAPI dependency helpers.

Demo-grade auth: two static users (steward, contributor) from settings.
shortcut: no per-user identity stored on resources; owner-or-steward enforcement deferred to P1-J.
"""

from __future__ import annotations

import hmac
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from bso.config import settings

_bearer = HTTPBearer(auto_error=False)


def _verify_credentials(username: str, password: str) -> str | None:
    """Return role if credentials match a known user, else None."""
    if hmac.compare_digest(username, settings.steward_username) and hmac.compare_digest(
        password, settings.steward_password
    ):
        return "STEWARD"
    if hmac.compare_digest(username, settings.contributor_username) and hmac.compare_digest(
        password, settings.contributor_password
    ):
        return "CONTRIBUTOR"
    return None


def create_token(username: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode(
        {"sub": username, "role": role, "exp": expire},
        settings.jwt_secret,
        algorithm="HS256",
    )


async def get_current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict[str, Any]:
    exc = HTTPException(
        status_code=401,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if creds is None:
        raise exc
    try:
        payload = jwt.decode(
            creds.credentials,
            settings.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        username: str | None = payload.get("sub")
        role: str | None = payload.get("role")
        if not username or not role:
            raise exc
    except jwt.PyJWTError:
        raise exc
    return {"username": username, "role": role}


UserDep = Annotated[dict[str, Any], Depends(get_current_user)]


async def require_contributor(user: UserDep) -> dict[str, Any]:
    if user["role"] not in ("CONTRIBUTOR", "STEWARD"):
        raise HTTPException(status_code=403, detail="Contributor or steward role required")
    return user


async def require_steward(user: UserDep) -> dict[str, Any]:
    if user["role"] != "STEWARD":
        raise HTTPException(status_code=403, detail="Steward role required")
    return user


ContributorDep = Annotated[dict[str, Any], Depends(require_contributor)]
StewardDep = Annotated[dict[str, Any], Depends(require_steward)]


def login(username: str, password: str) -> dict[str, str]:
    """Verify credentials and return a token response dict."""
    role = _verify_credentials(username, password)
    if role is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"access_token": create_token(username, role), "token_type": "bearer"}

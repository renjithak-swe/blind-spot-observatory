"""Auth API — token endpoint only.

POST /api/v1/auth/token — dev/test only (M01-S1): username → token from the dev issuer.
404 unless DEV_AUTH_ENABLED in development/test. Production identity is the OIDC BFF (M01-S4).
"""

from __future__ import annotations

from fastapi import APIRouter, Form

from bso.auth import dev_login

router = APIRouter(tags=["auth"])


@router.post("/api/v1/auth/token")
async def get_token(username: str = Form(..., max_length=64)) -> dict[str, str]:
    return await dev_login(username)

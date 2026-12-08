"""Auth API — token endpoint only.

POST /api/v1/auth/token — dev/test only (M01-S1): username → token from the dev issuer.
404 unless DEV_AUTH_ENABLED in development/test. Production identity is the OIDC BFF (M01-S4).
"""

from __future__ import annotations

from fastapi import APIRouter, Form

from bso import admission
from bso.auth import dev_login
from bso.config import settings

router = APIRouter(tags=["auth"])


# Each new dev username provisions an actor row: throttle per peer (M02-S3).
@router.post("/api/v1/auth/token", dependencies=[admission.peer_rate_limit(
    "dev-login", lambda: admission.Limit(settings.dev_login_per_minute, settings.dev_login_per_minute))])
async def get_token(username: str = Form(..., max_length=64)) -> dict[str, str]:
    return await dev_login(username)

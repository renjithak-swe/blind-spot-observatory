"""Auth API — token endpoint only.

E24-001: POST /api/v1/auth/token — exchange credentials for a JWT
"""

from __future__ import annotations

from fastapi import APIRouter, Form

from bso.auth import login

router = APIRouter(tags=["auth"])


@router.post("/api/v1/auth/token")
async def get_token(
    username: str = Form(...),
    password: str = Form(...),
) -> dict[str, str]:
    return login(username, password)

"""Test identity: tokens come from the real dev-login path (no token-minting backdoor)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from bso.config import settings
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool


def dev_token(client: Any, username: str) -> str:
    """Token for `username` via POST /api/v1/auth/token (provisions the actor on first use)."""
    r = client.post("/api/v1/auth/token", data={"username": username})
    assert r.status_code == 200, r.text
    return str(r.json()["access_token"])


@asynccontextmanager
async def db() -> AsyncIterator[AsyncSession]:
    """A transaction on the test DB with its own NullPool engine (safe across event loops)."""
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    try:
        async with AsyncSession(engine) as s, s.begin():
            yield s
    finally:
        await engine.dispose()

import os

os.environ.setdefault("JWT_SECRET", "test-only-secret-not-for-production")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient

from bso.auth import create_token
from bso.main import app


def make_token(role: str = "STEWARD", sub: str = "test") -> str:
    return create_token(sub, role)


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c

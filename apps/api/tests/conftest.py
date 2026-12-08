import os

import pytest
from sqlalchemy.engine import make_url

# Test DB guard: tests write and delete rows, so they must never reach the dev database.
_TEST_URL = os.environ.get("BSO_TEST_DATABASE_URL", "")
try:  # parse exactly as SQLAlchemy will (decoded query keys, userinfo edge cases)
    _U = make_url(_TEST_URL)
    _OK = (_U.database or "").endswith("_test") and not {"database", "dbname"} & {k.lower() for k in _U.query}
except Exception:
    _OK = False
if not _OK:
    pytest.exit(
        "BSO_TEST_DATABASE_URL must be set to a database whose name ends in '_test' "
        "(see infra/docker-compose.test.yml). Refusing to run against any other database.",
        returncode=4,
    )
os.environ["DATABASE_URL"] = _TEST_URL

os.environ.setdefault("JWT_SECRET", "test-only-secret-not-for-production")

from bso.auth import create_token  # noqa: E402
from bso.config import settings  # noqa: E402
from bso.main import app  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

assert settings.database_url == _TEST_URL, "settings did not pick up the test database URL"


def make_token(role: str = "STEWARD", sub: str = "test") -> str:
    return create_token(sub, role)


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c

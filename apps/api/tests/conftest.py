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
# Dev/test identity (M01-S1): username-only tokens; "test" and "steward" get a global STEWARD grant.
os.environ["BSO_ENV"] = "test"
os.environ["DEV_AUTH_ENABLED"] = "true"
os.environ["DEV_STEWARDS"] = "test,steward"

from bso.config import settings  # noqa: E402
from bso.main import app  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

assert settings.database_url == _TEST_URL, "settings did not pick up the test database URL"


@pytest.fixture
async def client() -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture(autouse=True)
async def _dispose_app_pool():
    """Each async test runs on its own event loop; drop pooled app connections bound to it.
    (TestClient tests get this from the app lifespan; ASGITransport tests do not.)"""
    yield
    from bso.db.session import engine
    await engine.dispose()


@pytest.fixture(autouse=True)
def _reset_admission(monkeypatch):
    """Rate buckets and upstream slots are process state: every test starts with full buckets.
    Jobs never finish in tests (no worker), so the persistent test DB piles up QUEUED jobs: the
    global cap is lifted here, and the tests of that cap set their own. Same for the pixel budget."""
    from bso import admission
    from bso.config import settings
    monkeypatch.setattr(settings, "max_active_jobs_total", 10**6)
    # Fixtures create whole-scene experiments (no AOI); the pixel-budget tests set their own budget.
    monkeypatch.setattr(settings, "max_job_pixels", 10.0**12)
    admission.reset()
    yield
    admission.reset()

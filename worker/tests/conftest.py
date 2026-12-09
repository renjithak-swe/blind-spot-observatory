"""Worker test configuration.

Session-scoped cleanup ensures the processing queue is empty before tests run,
preventing jobs left over from prior sessions from interfering with claim tests.
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from urllib.parse import parse_qs, unquote, urlsplit

import asyncpg
import pytest

# Test DB guard: tests write and delete rows, so they must never reach the dev database.
_TEST_URL = os.environ.get("BSO_TEST_DATABASE_URL", "")
_PARTS = urlsplit(_TEST_URL)
_KEYS = {k.lower() for k in parse_qs(_PARTS.query, keep_blank_values=True)}  # parse_qs decodes %64atabase
# "@" or "/" in the query means userinfo/host tricks (user:pw/x_test?@host/db): refuse.
if (not unquote(_PARTS.path).lstrip("/").endswith("_test") or {"database", "dbname"} & _KEYS
        or "@" in _PARTS.query or "/" in _PARTS.query or not _PARTS.hostname):
    pytest.exit(
        "BSO_TEST_DATABASE_URL must be set to a database whose name ends in '_test' "
        "(see infra/docker-compose.test.yml). Refusing to run against any other database.",
        returncode=4,
    )
os.environ["DATABASE_URL"] = _TEST_URL.replace("+asyncpg", "", 1)
os.environ["BSO_ENV"] = "test"

from bso_worker.config import settings  # noqa: E402

_DSN = settings.database_url
assert os.environ["DATABASE_URL"] == _DSN, "worker settings did not pick up the test database URL"


@pytest.fixture(scope="session", autouse=True)
def cancel_stale_jobs() -> None:
    """Mark any QUEUED/RUNNING/RETRY_WAIT jobs from prior sessions as FAILED.

    Without this, claim tests non-deterministically return a stale job instead
    of the one the test fixture just inserted.
    """
    async def _cleanup() -> None:
        conn = await asyncpg.connect(_DSN)
        try:
            now = datetime.now(tz=timezone.utc)
            await conn.execute(
                "UPDATE bso.processing_attempt "
                "SET state = 'ABANDONED', finished_at = $1 "
                "WHERE state = 'RUNNING'",
                now,
            )
            await conn.execute(
                "UPDATE bso.processing_job "
                "SET status = 'FAILED', error_code = 'TEST_CLEANUP', "
                "finished_at = $1, updated_at = $1 "
                "WHERE status IN ('QUEUED', 'RUNNING', 'RETRY_WAIT', 'CANCEL_REQUESTED')",
                now,
            )
        finally:
            await conn.close()

    asyncio.run(_cleanup())

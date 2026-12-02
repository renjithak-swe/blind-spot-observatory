"""Worker test configuration.

Session-scoped cleanup ensures the processing queue is empty before tests run,
preventing jobs left over from prior sessions from interfering with claim tests.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import asyncpg
import pytest

_DSN = "postgresql://bso:bso_dev@127.0.0.1:5432/bso"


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
                "WHERE status IN ('QUEUED', 'RUNNING', 'RETRY_WAIT')",
                now,
            )
        finally:
            await conn.close()

    asyncio.run(_cleanup())

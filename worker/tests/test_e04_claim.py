"""E04 — increment 2: worker claim, lease and fencing tests.

Fencing-token scenario:
  Worker A claims job (gen=1). Lease expires. Worker B reclaims (gen=2).
  Worker A tries to renew lease → returns False (generation mismatch → rejected).

Requires live DB:  uv run pytest tests/test_e04_claim.py -v
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import asyncpg
import pytest
from bso_worker.claim import (
    mark_attempt_failed,
    renew_lease,
    try_claim,
)
from bso_worker.config import settings as _settings

DSN = _settings.database_url


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
async def conn():
    c = await asyncpg.connect(DSN)
    yield c
    await c.close()


@pytest.fixture
async def queued_job(conn: asyncpg.Connection):
    """Seed committed rows; clean up after the test."""
    import uuid as _uuid
    suffix = _uuid.uuid4().hex[:8]
    inv_id = await conn.fetchval(
        "INSERT INTO bso.investigation (slug, title) VALUES ($1, 'claim test') RETURNING id",
        f"e04-claim-{suffix}",
    )
    exp_id = await conn.fetchval(
        """INSERT INTO bso.processing_experiment
           (name, operation_name, operation_version, parameter_set, investigation_id, config_hash)
           VALUES ('claim-test', 'sentinel2_ndvi', '1.0.0', '{}'::jsonb, $1, 'testhash')
           RETURNING id""",
        inv_id,
    )
    job_id = await conn.fetchval(
        """INSERT INTO bso.processing_job (experiment_id, idempotency_key, request_fingerprint, status)
           VALUES ($1, $2, 'fp', 'QUEUED') RETURNING id""",
        exp_id,
        f"ikey-{suffix}",
    )
    yield job_id, exp_id
    # Clean up in FK-safe order
    await conn.execute(
        "DELETE FROM bso.processing_attempt WHERE processing_job_id = $1", job_id
    )
    await conn.execute("DELETE FROM bso.processing_job WHERE id = $1", job_id)
    await conn.execute("DELETE FROM bso.processing_experiment WHERE id = $1", exp_id)
    await conn.execute("DELETE FROM bso.investigation WHERE id = $1", inv_id)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_try_claim_takes_queued_job(conn, queued_job):
    job_id, _ = queued_job
    result = await try_claim(conn, worker_id="worker-A")
    assert result is not None
    assert result.job_id == job_id
    assert result.lease_generation == 1
    assert result.attempt_number == 1
    assert result.worker_id == "worker-A"

    # Job is now RUNNING
    status = await conn.fetchval(
        "SELECT status::text FROM bso.processing_job WHERE id = $1", job_id
    )
    assert status == "RUNNING"


async def test_try_claim_returns_none_when_no_jobs(conn):
    # Fresh connection with no QUEUED jobs (each test rolls back)
    result = await try_claim(conn, worker_id="worker-X")
    assert result is None


async def test_renew_lease_valid_generation(conn, queued_job):
    job_id, _ = queued_job
    claim = await try_claim(conn, worker_id="worker-A")
    assert claim is not None

    still_valid = await renew_lease(conn, job_id, claim.lease_generation, claim.attempt_id)
    assert still_valid == "RUNNING"


async def test_fencing_stale_worker_publish_rejected(conn, queued_job):
    """
    Worker A claims (gen=1). Lease is artificially expired.
    Worker B reclaims (gen=2). Worker A's lease renewal returns False.
    """
    job_id, _ = queued_job

    # Worker A claims
    claim_a = await try_claim(conn, worker_id="worker-A")
    assert claim_a is not None
    assert claim_a.lease_generation == 1

    # Expire A's lease directly so B can reclaim
    past = datetime.now(tz=timezone.utc) - timedelta(seconds=1)
    await conn.execute(
        "UPDATE bso.processing_job SET lease_expires_at = $1 WHERE id = $2",
        past, job_id,
    )

    # Worker B reclaims
    claim_b = await try_claim(conn, worker_id="worker-B")
    assert claim_b is not None
    assert claim_b.lease_generation == 2
    assert claim_b.worker_id == "worker-B"

    # Worker A's attempt to renew with gen=1 must be rejected
    still_valid = await renew_lease(
        conn, job_id, claim_a.lease_generation, claim_a.attempt_id
    )
    assert still_valid is None  # evicted

    # A's attempt record should be ABANDONED
    state = await conn.fetchval(
        "SELECT state::text FROM bso.processing_attempt WHERE id = $1",
        claim_a.attempt_id,
    )
    assert state == "ABANDONED"


async def test_mark_attempt_failed_non_retryable(conn, queued_job):
    job_id, _ = queued_job
    claim = await try_claim(conn, worker_id="worker-A")
    assert claim is not None

    await mark_attempt_failed(
        conn,
        job_id=job_id,
        attempt_id=claim.attempt_id,
        lease_generation=claim.lease_generation,
        failure_code="SSRF_BLOCKED",
        failure_message="Copernicus asset used s3:// scheme",
        retryable=False,
    )

    row = await conn.fetchrow(
        "SELECT status::text, error_code FROM bso.processing_job WHERE id = $1", job_id
    )
    assert row["status"] == "FAILED"
    assert row["error_code"] == "SSRF_BLOCKED"

    attempt = await conn.fetchrow(
        "SELECT state::text, failure_code FROM bso.processing_attempt WHERE id = $1",
        claim.attempt_id,
    )
    assert attempt["state"] == "FAILED"
    assert attempt["failure_code"] == "SSRF_BLOCKED"


async def test_mark_attempt_failed_retryable(conn, queued_job):
    job_id, _ = queued_job
    claim = await try_claim(conn, worker_id="worker-A")
    assert claim is not None

    await mark_attempt_failed(
        conn,
        job_id=job_id,
        attempt_id=claim.attempt_id,
        lease_generation=claim.lease_generation,
        failure_code="DOWNLOAD_TIMEOUT",
        failure_message="httpx read timeout",
        retryable=True,
        retry_delay_seconds=30,
    )

    row = await conn.fetchrow(
        "SELECT status::text, error_code FROM bso.processing_job WHERE id = $1", job_id
    )
    assert row["status"] == "RETRY_WAIT"
    assert row["error_code"] == "DOWNLOAD_TIMEOUT"


async def test_try_claim_waits_while_the_recovery_gate_is_closed(conn, queued_job):
    """Owner item 2: a restored database (gate closed or no row) is not worked on."""
    try:
        await conn.execute("UPDATE bso.recovery_state SET serving = false WHERE id = 1")
        assert await try_claim(conn, "w-gate") is None
        await conn.execute("DELETE FROM bso.recovery_state")
        assert await try_claim(conn, "w-gate") is None
    finally:
        await conn.execute("DELETE FROM bso.recovery_state")
        await conn.execute("INSERT INTO bso.recovery_state (id, serving) VALUES (1, true)")
    assert await try_claim(conn, "w-gate") is not None

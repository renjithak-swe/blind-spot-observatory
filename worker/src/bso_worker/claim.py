"""Job claim and lease management.

Uses SELECT ... FOR UPDATE SKIP LOCKED to atomically claim one QUEUED job,
or reclaim a RUNNING job whose lease has expired.

Fencing-token pattern: every state write must include
  WHERE id = :job_id AND lease_generation = :gen
to reject stale workers.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import asyncpg

log = logging.getLogger(__name__)

LEASE_SECONDS = 120       # initial lease duration
HEARTBEAT_INTERVAL = 30   # seconds between renewals


@dataclass
class ClaimResult:
    job_id: uuid.UUID
    experiment_id: uuid.UUID
    attempt_id: uuid.UUID
    attempt_number: int
    lease_generation: int
    worker_id: str
    operation_name: str
    operation_version: str
    parameter_set: dict[str, Any]
    investigation_id: uuid.UUID
    aoi_version_id: uuid.UUID | None


async def try_claim(conn: asyncpg.Connection, worker_id: str, *,
                    lease_seconds: int = LEASE_SECONDS) -> ClaimResult | None:
    """Claim one ready job, or None. At-least-once: a job is ready when it is QUEUED or RETRY_WAIT
    and due, or RUNNING / CANCEL_REQUESTED with an expired lease (its worker is gone).

    Jobs that cannot run are finalised on the way (M02-S5): a cancel request with no live worker
    becomes CANCELLED, and a job that has used max_attempts becomes FAILED (ATTEMPTS_EXHAUSTED),
    so a poison job whose worker keeps dying is not reclaimed forever.
    """
    # Recovery gate (owner item 2): a restored database is not worked on until its disclosure
    # and withdrawal state is reconciled. No row = restored = closed.
    if await conn.fetchval("SELECT serving FROM bso.recovery_state WHERE id = 1") is not True:
        return None
    for _ in range(20):  # each pass finalises or claims one job
        now = datetime.now(tz=UTC)
        async with conn.transaction():
            row = await conn.fetchrow("""
                SELECT pj.id, pj.experiment_id, pj.attempt_count, pj.max_attempts, pj.lease_generation,
                       pj.status::text AS status,
                       pe.operation_name, pe.operation_version, pe.parameter_set,
                       pe.investigation_id, pe.aoi_version_id
                FROM bso.processing_job pj
                JOIN bso.processing_experiment pe ON pe.id = pj.experiment_id
                WHERE (pj.status IN ('QUEUED', 'RETRY_WAIT') AND pj.available_at <= $1)
                   OR (pj.status = 'RUNNING' AND pj.lease_expires_at < $1)
                   OR (pj.status = 'CANCEL_REQUESTED' AND (pj.lease_expires_at IS NULL OR pj.lease_expires_at < $1))
                ORDER BY pj.created_at, pj.id
                FOR UPDATE OF pj SKIP LOCKED
                LIMIT 1
            """, now)
            if row is None:
                return None
            job_id = row["id"]
            # Any attempt still marked RUNNING belongs to a worker that lost its lease.
            await conn.execute("""
                UPDATE bso.processing_attempt SET state = 'ABANDONED', finished_at = $1
                WHERE processing_job_id = $2 AND state = 'RUNNING'
            """, now, job_id)
            if row["status"] == "CANCEL_REQUESTED":
                await _finish(conn, job_id, "CANCELLED", None, None, now)
                continue
            if row["attempt_count"] >= row["max_attempts"]:
                await _finish(conn, job_id, "FAILED", "ATTEMPTS_EXHAUSTED",
                              f"{row['attempt_count']} attempts used; the last worker did not finish", now)
                continue

            new_gen = row["lease_generation"] + 1
            new_attempt_number = row["attempt_count"] + 1
            lease_expires = now + timedelta(seconds=lease_seconds)
            # The row is locked FOR UPDATE: no other claimer can change it before this commits.
            await conn.execute("""
                UPDATE bso.processing_job
                SET status = 'RUNNING', lease_owner = $1, lease_expires_at = $2, lease_generation = $3,
                    attempt_count = $4, started_at = COALESCE(started_at, $5), updated_at = $5
                WHERE id = $6
            """, worker_id, lease_expires, new_gen, new_attempt_number, now, job_id)
            attempt_id = await conn.fetchval("""
                INSERT INTO bso.processing_attempt
                    (processing_job_id, attempt_number, state, worker_id, lease_generation,
                     lease_expires_at, heartbeat_at, started_at)
                VALUES ($1, $2, 'RUNNING', $3, $4, $5, $6, $6)
                RETURNING id
            """, job_id, new_attempt_number, worker_id, new_gen, lease_expires, now)
            params = row["parameter_set"]
            return ClaimResult(
                job_id=job_id,
                experiment_id=row["experiment_id"],
                attempt_id=attempt_id,
                attempt_number=new_attempt_number,
                lease_generation=new_gen,
                worker_id=worker_id,
                operation_name=row["operation_name"],
                operation_version=row["operation_version"],
                parameter_set=json.loads(params) if isinstance(params, str) else dict(params),
                investigation_id=row["investigation_id"],
                aoi_version_id=row["aoi_version_id"],
            )
    return None


async def _finish(conn: asyncpg.Connection, job_id: uuid.UUID, status: str, code: str | None,
                  detail: str | None, now: datetime) -> None:
    await conn.execute("""
        UPDATE bso.processing_job
        SET status = CAST($2 AS bso.processing_job_state), lease_owner = NULL, lease_expires_at = NULL,
            finished_at = $3, updated_at = $3, error_code = COALESCE($4, error_code),
            error_detail = COALESCE($5, error_detail)
        WHERE id = $1
    """, job_id, status, now, code, detail)


async def renew_lease(
    conn: asyncpg.Connection,
    job_id: uuid.UUID,
    lease_generation: int,
    attempt_id: uuid.UUID,
    *,
    lease_seconds: int = LEASE_SECONDS,
) -> str | None:
    """Extend the lease. Returns the job status ('RUNNING', or 'CANCEL_REQUESTED': stop and
    cancel), or None when the lease is no longer this attempt's (evicted: stop, publish nothing)."""
    now = datetime.now(tz=UTC)
    new_expires = now + timedelta(seconds=lease_seconds)
    async with conn.transaction():
        status = await conn.fetchval("""
            UPDATE bso.processing_job SET lease_expires_at = $1, updated_at = $2
            WHERE id = $3 AND lease_generation = $4 AND status IN ('RUNNING', 'CANCEL_REQUESTED')
            RETURNING status::text
        """, new_expires, now, job_id, lease_generation)
        if status is None:
            return None
        await conn.execute("""
            UPDATE bso.processing_attempt SET heartbeat_at = $1, lease_expires_at = $2
            WHERE id = $3 AND state = 'RUNNING'
        """, now, new_expires, attempt_id)
    return str(status)


async def mark_attempt_failed(
    conn: asyncpg.Connection,
    job_id: uuid.UUID,
    attempt_id: uuid.UUID,
    lease_generation: int,
    failure_code: str,
    failure_message: str,
    retryable: bool,
    retry_delay_seconds: int = 60,
) -> bool:
    """Record a failed attempt under the fence. A retryable failure waits for another attempt
    unless max_attempts is used up. Returns False (and writes nothing) for a stale worker."""
    now = datetime.now(tz=UTC)
    async with conn.transaction():
        job = await conn.fetchrow("""
            SELECT lease_generation, attempt_count, max_attempts, status::text AS status
            FROM bso.processing_job WHERE id = $1 FOR UPDATE
        """, job_id)
        if job is None or job["lease_generation"] != lease_generation or job["status"] not in (
                "RUNNING", "CANCEL_REQUESTED"):
            return False
        await conn.execute("""
            UPDATE bso.processing_attempt
            SET state = 'FAILED', finished_at = $1, failure_code = $2, failure_message = $3
            WHERE id = $4 AND state = 'RUNNING'
        """, now, failure_code, failure_message[:2000], attempt_id)
        if job["status"] == "CANCEL_REQUESTED":
            await _finish(conn, job_id, "CANCELLED", None, None, now)
        elif retryable and job["attempt_count"] < job["max_attempts"]:
            await conn.execute("""
                UPDATE bso.processing_job
                SET status = 'RETRY_WAIT', lease_owner = NULL, lease_expires_at = NULL, available_at = $1,
                    error_code = $2, error_detail = $3, updated_at = $4
                WHERE id = $5
            """, now + timedelta(seconds=retry_delay_seconds), failure_code, failure_message[:2000], now, job_id)
        else:
            code = failure_code if not retryable else "ATTEMPTS_EXHAUSTED"
            await _finish(conn, job_id, "FAILED", code, f"{failure_code}: {failure_message}"[:2000], now)
    return True


async def mark_cancelled(conn: asyncpg.Connection, job_id: uuid.UUID, attempt_id: uuid.UUID,
                         lease_generation: int) -> bool:
    """The worker stopped for a cancel request: attempt and job become CANCELLED, under the fence."""
    now = datetime.now(tz=UTC)
    async with conn.transaction():
        job = await conn.fetchrow("SELECT lease_generation, status::text AS status FROM bso.processing_job "
                                  "WHERE id = $1 FOR UPDATE", job_id)
        if job is None or job["lease_generation"] != lease_generation or job["status"] not in (
                "RUNNING", "CANCEL_REQUESTED"):
            return False
        await conn.execute("""UPDATE bso.processing_attempt SET state = 'CANCELLED', finished_at = $1
                              WHERE id = $2 AND state = 'RUNNING'""", now, attempt_id)
        await _finish(conn, job_id, "CANCELLED", None, None, now)
    return True

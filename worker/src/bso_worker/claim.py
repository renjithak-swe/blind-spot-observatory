"""Job claim and lease management.

Uses SELECT ... FOR UPDATE SKIP LOCKED to atomically claim one QUEUED job,
or reclaim a RUNNING job whose lease has expired.

Fencing-token pattern: every state write must include
  WHERE id = :job_id AND lease_generation = :gen
to reject stale workers.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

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
    parameter_set: dict
    investigation_id: uuid.UUID
    aoi_version_id: uuid.UUID | None


async def try_claim(conn: asyncpg.Connection, worker_id: str) -> ClaimResult | None:
    """Claim one ready job. Returns None if no job is available.

    Handles two cases in a single query:
    - QUEUED jobs ready to start (available_at <= now)
    - RUNNING jobs whose lease expired (stale worker takeover)
    """
    now = datetime.now(tz=timezone.utc)
    async with conn.transaction():
        row = await conn.fetchrow("""
            SELECT pj.id, pj.experiment_id, pj.attempt_count, pj.lease_generation,
                   pe.operation_name, pe.operation_version, pe.parameter_set,
                   pe.investigation_id, pe.aoi_version_id
            FROM bso.processing_job pj
            JOIN bso.processing_experiment pe ON pe.id = pj.experiment_id
            WHERE (
                (pj.status = 'QUEUED' AND pj.available_at <= $1)
                OR
                (pj.status = 'RUNNING' AND pj.lease_expires_at < $1)
            )
            ORDER BY pj.created_at
            FOR UPDATE OF pj SKIP LOCKED
            LIMIT 1
        """, now)
        if row is None:
            return None

        job_id = row["id"]
        new_gen = row["lease_generation"] + 1
        new_attempt_number = row["attempt_count"] + 1
        lease_expires = now + timedelta(seconds=LEASE_SECONDS)

        # Mark any previous attempt as ABANDONED (stale reclaim scenario)
        await conn.execute("""
            UPDATE bso.processing_attempt
            SET state = 'ABANDONED', finished_at = $1
            WHERE processing_job_id = $2
              AND state = 'RUNNING'
        """, now, job_id)

        # Update job: RUNNING, new lease generation, increment attempt_count
        updated = await conn.execute("""
            UPDATE bso.processing_job
            SET status = 'RUNNING',
                lease_owner = $1,
                lease_expires_at = $2,
                lease_generation = $3,
                attempt_count = $4,
                started_at = COALESCE(started_at, $5),
                updated_at = $5
            WHERE id = $6
              AND lease_generation = $7
        """, worker_id, lease_expires, new_gen, new_attempt_number, now, job_id, row["lease_generation"])

        if updated == "UPDATE 0":
            # Another worker just took it
            return None

        # Create attempt record
        attempt_id = await conn.fetchval("""
            INSERT INTO bso.processing_attempt
                (processing_job_id, attempt_number, state, worker_id, lease_generation,
                 lease_expires_at, heartbeat_at, started_at)
            VALUES ($1, $2, 'RUNNING', $3, $4, $5, $6, $6)
            RETURNING id
        """, job_id, new_attempt_number, worker_id, new_gen, lease_expires, now)

        return ClaimResult(
            job_id=job_id,
            experiment_id=row["experiment_id"],
            attempt_id=attempt_id,
            attempt_number=new_attempt_number,
            lease_generation=new_gen,
            worker_id=worker_id,
            operation_name=row["operation_name"],
            operation_version=row["operation_version"],
            parameter_set=__import__("json").loads(row["parameter_set"]) if isinstance(row["parameter_set"], str) else dict(row["parameter_set"]),
            investigation_id=row["investigation_id"],
            aoi_version_id=row["aoi_version_id"],
        )


async def renew_lease(
    conn: asyncpg.Connection,
    job_id: uuid.UUID,
    lease_generation: int,
    attempt_id: uuid.UUID,
) -> bool:
    """Renew the lease. Returns False if generation no longer matches (evicted)."""
    now = datetime.now(tz=timezone.utc)
    new_expires = now + timedelta(seconds=LEASE_SECONDS)
    result = await conn.execute("""
        UPDATE bso.processing_job
        SET lease_expires_at = $1, updated_at = $2
        WHERE id = $3 AND lease_generation = $4
    """, new_expires, now, job_id, lease_generation)
    if result == "UPDATE 0":
        return False
    await conn.execute("""
        UPDATE bso.processing_attempt
        SET heartbeat_at = $1, lease_expires_at = $2
        WHERE id = $3
    """, now, new_expires, attempt_id)
    return True


async def heartbeat_task(
    conn: asyncpg.Connection,
    job_id: uuid.UUID,
    lease_generation: int,
    attempt_id: uuid.UUID,
    stop_event: asyncio.Event,
) -> None:
    """Background task: renew lease every HEARTBEAT_INTERVAL seconds until stopped."""
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(asyncio.shield(stop_event.wait()), timeout=HEARTBEAT_INTERVAL)
        except asyncio.TimeoutError:
            pass
        if stop_event.is_set():
            break
        still_valid = await renew_lease(conn, job_id, lease_generation, attempt_id)
        if not still_valid:
            log.warning("Lease lost for job %s gen %d — stopping heartbeat", job_id, lease_generation)
            stop_event.set()
            break


async def mark_attempt_failed(
    conn: asyncpg.Connection,
    job_id: uuid.UUID,
    attempt_id: uuid.UUID,
    lease_generation: int,
    failure_code: str,
    failure_message: str,
    retryable: bool,
    retry_delay_seconds: int = 60,
) -> None:
    """Mark the attempt and job as failed. Schedules retry if retryable."""
    now = datetime.now(tz=timezone.utc)
    await conn.execute("""
        UPDATE bso.processing_attempt
        SET state = 'FAILED', finished_at = $1,
            failure_code = $2, failure_message = $3
        WHERE id = $4
    """, now, failure_code, failure_message, attempt_id)

    next_status = "RETRY_WAIT" if retryable else "FAILED"
    # available_at = now + backoff if retrying; leave as-is for FAILED
    if retryable:
        await conn.execute("""
            UPDATE bso.processing_job
            SET status = $1::bso.processing_job_state,
                lease_owner = NULL,
                available_at = $2,
                error_code = $3,
                error_detail = $4,
                updated_at = $5
            WHERE id = $6 AND lease_generation = $7
        """, next_status, now + timedelta(seconds=retry_delay_seconds),
            failure_code, failure_message, now, job_id, lease_generation)
    else:
        await conn.execute("""
            UPDATE bso.processing_job
            SET status = 'FAILED',
                lease_owner = NULL,
                finished_at = $1,
                error_code = $2,
                error_detail = $3,
                updated_at = $1
            WHERE id = $4 AND lease_generation = $5
        """, now, failure_code, failure_message, job_id, lease_generation)

"""Worker main loop (M02-S5): claim and run jobs until stopped.

Errors outside an attempt's own handling (e.g. the database is unreachable) are logged and the
loop waits and continues: the attempt's lease then expires and the next claim retries the job.
SIGTERM/SIGINT stop claiming; a running attempt is cancelled (its child killed) and left to expire.
"""

import asyncio
import contextlib
import logging
import signal
import socket
import uuid

import asyncpg

from bso_worker.config import settings
from bso_worker.jobs import DB_ERRORS, Limits, S3Storage, run_once

logger = logging.getLogger(__name__)


async def poll_jobs() -> None:
    worker_id = f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    storage = S3Storage(endpoint_url=settings.s3_endpoint_url, access_key=settings.s3_access_key,
                        secret_key=settings.s3_secret_key, bucket=settings.s3_bucket, region=settings.s3_region)
    limits = Limits(allowed_hosts=[h.strip() for h in settings.allowed_asset_hosts.split(",") if h.strip()],
                    tmp_root=settings.work_dir, memory_bytes=settings.job_memory_bytes,
                    max_download_bytes=settings.max_download_bytes)
    # command_timeout: a half-open connection must not hang a renewal or a write forever.
    pool = await asyncpg.create_pool(settings.database_url, min_size=1, max_size=4, command_timeout=30)
    logger.info("worker %s polling", worker_id)
    try:
        while not stop.is_set():
            run = asyncio.ensure_future(run_once(pool, worker_id, storage, limits=limits))
            stopping = asyncio.ensure_future(stop.wait())
            await asyncio.wait({run, stopping}, return_when=asyncio.FIRST_COMPLETED)
            stopping.cancel()
            if not run.done():
                run.cancel()
                await asyncio.gather(run, return_exceptions=True)
                break
            try:
                outcome = run.result()
            except DB_ERRORS as exc:
                logger.error("worker loop: database or storage unavailable (%s); retrying", type(exc).__name__)
                outcome = None
            except Exception:  # never let one bad job stop the worker; its lease expires and it retries
                logger.exception("worker loop: unexpected error; continuing")
                outcome = None
            if outcome is None:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), settings.poll_interval_seconds)
    finally:
        await pool.close()
        logger.info("worker %s stopped", worker_id)

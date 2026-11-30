import asyncio
import logging

import asyncpg

from bso_worker.config import settings

logger = logging.getLogger(__name__)


async def poll_jobs() -> None:
    """
    Main job polling loop. Uses SELECT FOR UPDATE SKIP LOCKED against
    bso.processing_job. E01 adds the job tables; this loop is the entry point.
    """
    conn: asyncpg.Connection = await asyncpg.connect(settings.database_url)
    logger.info("Worker connected to database")
    try:
        while True:
            # Job dispatch will be added in E04 once processing_job table exists
            logger.debug("Polling for jobs (no job tables yet — waiting for E01)")
            await asyncio.sleep(settings.poll_interval_seconds)
    finally:
        await conn.close()

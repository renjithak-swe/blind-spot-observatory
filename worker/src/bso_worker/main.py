import asyncio
import logging

from bso_worker.queue import poll_jobs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-5s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    logger.info("BSO worker starting")
    await poll_jobs()


if __name__ == "__main__":
    asyncio.run(main())

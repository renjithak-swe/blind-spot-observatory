from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bso.config import settings

engine = create_async_engine(settings.database_url, echo=settings.debug)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncIterator[AsyncSession]:
    """One transaction per request (CLAUDE.md session pattern)."""
    async with async_session_factory() as session:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with session.begin():
            yield session


# scope="function": commit before the response is sent. With the default ("request") FastAPI runs
# the exit after the response, so a client could get 201 for a transaction that then fails, or
# read before its own write committed (seen in the backup drill, 2026-12-08).
DbDep = Annotated[AsyncSession, Depends(get_db, scope="function")]

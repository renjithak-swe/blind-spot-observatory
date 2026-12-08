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


DbDep = Annotated[AsyncSession, Depends(get_db)]

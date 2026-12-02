from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from bso.db.session import engine
from bso.modules.auth.router import router as auth_router
from bso.modules.catalogue.router import router as catalogue_router
from bso.modules.evidence.router import router as evidence_router
from bso.modules.comparison.router import router as comparison_router
from bso.modules.contributions.router import router as contributions_router
from bso.modules.proposals.router import router as proposals_router
from bso.modules.provenance.router import router as provenance_router
from bso.modules.reviews.router import router as reviews_router
from bso.modules.annotations.router import router as annotations_router
from bso.modules.investigations.router import router as investigations_router
from bso.modules.limitations.router import router as limitations_router
from bso.modules.processing.router import router as processing_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    async with engine.begin() as conn:
        await conn.execute(text("SELECT 1"))
    yield
    await engine.dispose()


app = FastAPI(title="Blind Spot Observatory API", version="0.1.0", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(catalogue_router)
app.include_router(evidence_router)
app.include_router(processing_router)
app.include_router(limitations_router)
app.include_router(investigations_router)
app.include_router(comparison_router)
app.include_router(contributions_router)
app.include_router(proposals_router)
app.include_router(provenance_router)
app.include_router(reviews_router)
app.include_router(annotations_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}

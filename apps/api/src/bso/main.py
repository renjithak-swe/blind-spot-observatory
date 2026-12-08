from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from bso.admission import BodyLimit
from bso.config import settings
from bso.db.session import engine
from bso.modules.annotations.router import router as annotations_router
from bso.modules.auth.router import router as auth_router
from bso.modules.catalogue.router import router as catalogue_router
from bso.modules.comparison.router import router as comparison_router
from bso.modules.contributions.router import router as contributions_router
from bso.modules.evidence.router import router as evidence_router
from bso.modules.investigations.router import router as investigations_router
from bso.modules.limitations.router import router as limitations_router
from bso.modules.processing.router import router as processing_router
from bso.modules.proposals.router import router as proposals_router
from bso.modules.provenance.router import router as provenance_router
from bso.modules.reviews.router import router as reviews_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    async with engine.begin() as conn:
        await conn.execute(text("SELECT 1"))
    yield
    await engine.dispose()



# The schema and interactive docs list every route; serve them only outside production (M02-S2B).
_docs = settings.bso_env != "production"
app = FastAPI(
    title="Blind Spot Observatory API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if _docs else None,
    redoc_url="/redoc" if _docs else None,
    openapi_url="/openapi.json" if _docs else None,
)
app.add_middleware(BodyLimit, max_bytes=settings.max_body_bytes)  # M02-S3: 413 before any parsing


@app.middleware("http")
async def tiles_never_cached(request: Request, call_next: Any) -> Any:
    """Every tile answer, errors included, is private and unstored (M02-S4 review)."""
    response = await call_next(request)
    if "/tiles/" in request.url.path:
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Vary"] = "Authorization, Cookie"
    return response


@app.exception_handler(RequestValidationError)
async def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """422 with type, location and message only. The default echoes the client's input, which
    reflects their data back and fails to encode NaN/Infinity (a 500; M02-S3)."""
    errors = [{k: e[k] for k in ("type", "loc", "msg") if k in e} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})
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

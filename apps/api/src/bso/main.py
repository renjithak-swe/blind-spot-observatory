import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from bso import recovery
from bso.admission import BodyLimit
from bso.config import settings
from bso.db.session import async_session_factory, engine
from bso.modules.annotations.router import router as annotations_router
from bso.modules.aoi.router import router as aoi_router
from bso.modules.auth.router import router as auth_router
from bso.modules.blindspots.router import router as blindspots_router
from bso.modules.capabilities.router import router as capabilities_router
from bso.modules.catalogue.router import router as catalogue_router
from bso.modules.comparison.router import router as comparison_router
from bso.modules.contributions.constellation import router as constellation_router
from bso.modules.contributions.drafts import router as contribution_drafts_router
from bso.modules.contributions.router import router as contributions_router
from bso.modules.evidence.router import router as evidence_router
from bso.modules.handoff.router import router as handoff_router
from bso.modules.investigations.router import router as investigations_router
from bso.modules.limitations.router import router as limitations_router
from bso.modules.places.router import router as places_router
from bso.modules.blindspots.coverage import router as coverage_router
from bso.modules.sceneview.router import router as scene_view_router
from bso.modules.terrain.router import router as terrain_router
from bso.modules.processing.router import router as processing_router
from bso.modules.proposals.collab import router as proposal_collab_router
from bso.modules.proposals.router import router as proposals_router
from bso.modules.provenance.router import router as provenance_router
from bso.modules.reviews.dialogue import router as dialogue_router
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
async def recovery_gate(request: Request, call_next: Any) -> Any:
    """A restored database is not served until disclosure and withdrawal state is reconciled
    (bso/recovery.py). /health stays up and reports the gate, so operators can see it."""
    if request.url.path != "/health":
        try:
            async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
                async with s.begin():
                    serving = await recovery.gate_open(s)
        except (SQLAlchemyError, OSError) as exc:  # DB unreachable or failing: fail closed
            logging.getLogger("bso.recovery").warning("recovery gate unreadable, serving 503: %s", type(exc).__name__)
            serving = False
        if not serving:
            return JSONResponse(status_code=503, headers={"Retry-After": "300"},
                                content={"detail": "Recovery in progress: restored data is not served until "
                                                   "disclosure and withdrawal state is reconciled"})
    return await call_next(request)


@app.middleware("http")
async def tiles_never_cached(request: Request, call_next: Any) -> Any:
    """Every API answer, tiles and errors included, is private and unstored (M02-S4 review). Since
    M01-S4 the credential can be a cookie, and shared caches do not treat cookies like Authorization."""
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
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
app.include_router(terrain_router)
app.include_router(scene_view_router)
app.include_router(coverage_router)
app.include_router(catalogue_router)
app.include_router(evidence_router)
app.include_router(processing_router)
app.include_router(limitations_router)
app.include_router(investigations_router)
app.include_router(comparison_router)
app.include_router(contributions_router)
app.include_router(contribution_drafts_router)
app.include_router(proposals_router)
app.include_router(provenance_router)
app.include_router(reviews_router)
app.include_router(dialogue_router)
app.include_router(proposal_collab_router)
app.include_router(constellation_router)
app.include_router(annotations_router)
app.include_router(places_router)
app.include_router(aoi_router)
app.include_router(handoff_router)
app.include_router(blindspots_router)
app.include_router(capabilities_router)


@app.get("/health")
async def health() -> dict[str, str]:
    try:
        async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
            async with s.begin():
                serving = await recovery.gate_open(s)
    except (SQLAlchemyError, OSError):
        serving = False
    return {"status": "ok", "recovery_gate": "open" if serving else "closed"}

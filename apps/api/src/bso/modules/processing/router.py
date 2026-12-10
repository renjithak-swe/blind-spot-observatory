"""Processing API — experiment creation and job queuing.

PO-040: POST /api/v1/processing-experiments
PO-041: POST /api/v1/processing-experiments/{id}/jobs
PO-042: GET  /api/v1/processing-jobs/{id}
PO-043: GET  /api/v1/processing-experiments/{id}/manifest

shortcut: no auth enforcement (D-04 open); all endpoints are open for M1.

SQL note: use CAST(:p AS type) everywhere — asyncpg rejects :p::type casts.
Pass Python datetime for timestamptz, Python list for text[].
"""

from __future__ import annotations

import json
import logging
import math
import re
from typing import Annotated, Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Header, HTTPException, Path, Response
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import text

from bso import admission, policy
from bso.admission import PageDep
from bso.auth import ActorDep, OptionalActorDep
from bso.config import settings
from bso.db.session import DbDep, async_session_factory
from bso.modules.catalogue.router import ProvidersConfigDep
from bso.modules.processing import compatibility
from bso.modules.processing.fingerprint import config_hash, request_fingerprint

log = logging.getLogger(__name__)
router = APIRouter(tags=["processing"])


# ---------------------------------------------------------------------------
# DB dependency
# ---------------------------------------------------------------------------



# ---------------------------------------------------------------------------
# Request / response DTOs
# ---------------------------------------------------------------------------

class ExperimentInput(BaseModel):
    evidence_version_id: UUID
    input_role: str
    input_order: int = 0


# Operations the platform can run, with the parameter values each accepts (M02-S3 admission).
# The worker implements sentinel2_ndvi 1.0.0; parameter semantics belong to M05.
# source_preview 1.0.0 (M04-S4): the provider's true-colour asset clipped to the area; not analysis.
_OPERATIONS: dict[tuple[str, str], dict[str, frozenset[str]]] = {
    ("sentinel2_ndvi", "1.0.0"): {"cloud_mask_policy": frozenset({"strict"})},
    # 2.0.0 (M05): declared calibration, AOI polygon, SCL mask, area statistics (worker ndvi_method).
    ("sentinel2_ndvi", "2.0.0"): {"cloud_mask_policy": frozenset({"strict"})},
    # Landsat NDVI: pixels from the Planetary Computer copy, QA_PIXEL mask (worker ops.landsat_ndvi).
    ("landsat_ndvi", "1.0.0"): {"cloud_mask_policy": frozenset({"strict"})},
    # ndvi_difference 1.0.0 (M05): later minus earlier of two compatible NDVI 2.0.0 products.
    ("ndvi_difference", "1.0.0"): {},
    ("source_preview", "1.0.0"): {},
    # missingness 1.0.0 (M06): six-class spatial missingness of one scene over the AOI.
    ("missingness", "1.0.0"): {"policy": frozenset({"s2-l2a-missingness/1"})},
}


# Operations whose inputs have roles by position: input order is part of their fingerprint.
_ORDERED_INPUTS = frozenset({"ndvi_difference"})


class CreateExperimentRequest(BaseModel):
    investigation_id: UUID
    name: str
    description: str | None = None
    operation_name: str
    operation_version: str
    parameters: dict[str, Any] = {}
    inputs: list[ExperimentInput] = Field(..., max_length=20)
    aoi_version_id: UUID | None = None
    parent_experiment_id: UUID | None = None

    @model_validator(mode="after")
    def known_operation(self) -> CreateExperimentRequest:
        allowed = _OPERATIONS.get((self.operation_name, self.operation_version))
        if allowed is None:
            raise ValueError(f"unknown operation; supported: {sorted(f'{n} {v}' for n, v in _OPERATIONS)}")
        for key, value in self.parameters.items():
            if key not in allowed or value not in allowed[key]:
                raise ValueError(f"parameter {key!r} is not accepted with that value for this operation")
        return self

    @field_validator("inputs")
    @classmethod
    def at_least_one_input(cls, v: list[ExperimentInput]) -> list[ExperimentInput]:
        if not v:
            raise ValueError("at least one input is required")
        return v


class CreateExperimentResponse(BaseModel):
    experiment_id: str
    config_hash: str


class QueueJobResponse(BaseModel):
    job_id: str
    status: str
    was_existing: bool


class AttemptSummary(BaseModel):
    id: str
    attempt_number: int
    state: str
    worker_id: str | None
    started_at: str | None
    finished_at: str | None
    failure_code: str | None


class JobDetail(BaseModel):
    id: str
    experiment_id: str
    status: str
    attempt_count: int
    lease_generation: int
    error_code: str | None
    error_detail: str | None
    created_at: str
    started_at: str | None
    finished_at: str | None
    attempts: list[AttemptSummary] = []


# ---------------------------------------------------------------------------
# POST /api/v1/processing-experiments
# ---------------------------------------------------------------------------

@router.post(
    "/api/v1/processing-experiments",
    response_model=CreateExperimentResponse,
    status_code=201,
    dependencies=[admission.rate_limit("experiments", lambda: admission.Limit(30, 10))],
)
async def create_experiment(body: CreateExperimentRequest, db: DbDep, actor: ActorDep,
                            providers: ProvidersConfigDep) -> CreateExperimentResponse:
    await policy.require_investigation(db, actor, body.investigation_id, "write")

    # Inputs must be evidence registered in this investigation (no cross-investigation inputs).
    for inp in body.inputs:
        await policy.require_evidence_version_in(db, inp.evidence_version_id, body.investigation_id)
    for inp in body.inputs:
        ev_row = await db.execute(
            text("SELECT id FROM bso.evidence_version WHERE id = CAST(:id AS uuid)"),
            {"id": str(inp.evidence_version_id)},
        )
        if ev_row.fetchone() is None:
            raise HTTPException(
                status_code=422,
                detail=f"Evidence version {inp.evidence_version_id} not found",
            )


    # Each pixel method reads one sensor's bands. Another sensor is refused with its reason, never run
    # with the wrong bands.
    needs = {"sentinel2_ndvi": "sentinel-2-l2a", "missingness": "sentinel-2-l2a",
             "landsat_ndvi": "landsat-c2-l2"}.get(body.operation_name)
    if needs is not None:
        ids = {c.id for p in providers.providers.values() for c in p.collections.values() if c.product_family == needs}
        for inp in body.inputs:
            coll = (await db.execute(text("""
                SELECT src.collection_id FROM bso.evidence_version ev JOIN bso.evidence e ON e.id = ev.evidence_id
                JOIN bso.external_source src ON src.id = e.source_external_source_id WHERE ev.id = CAST(:v AS uuid)"""),
                {"v": str(inp.evidence_version_id)})).scalar_one_or_none()
            if coll is not None and coll not in ids:
                raise HTTPException(status_code=422, detail={"code": "sensor_not_supported", "message": (
                    f"{body.operation_name} needs {needs} scenes; this one is from {coll}.")})

    # Parent experiment and AOI must belong to the same investigation (422, identical for
    # missing, hidden and foreign ids; a missing id used to surface as a 500 FK error).
    if body.parent_experiment_id and (await db.execute(
        text("SELECT 1 FROM bso.processing_experiment WHERE id = CAST(:p AS uuid) AND investigation_id = CAST(:i AS uuid)"),
        {"p": str(body.parent_experiment_id), "i": str(body.investigation_id)},
    )).first() is None:
        raise HTTPException(status_code=422, detail="parent_experiment_id is not part of this investigation")
    if body.aoi_version_id and (await db.execute(
        text("SELECT 1 FROM bso.area_of_interest WHERE id = CAST(:a AS uuid) AND investigation_id = CAST(:i AS uuid)"),
        {"a": str(body.aoi_version_id), "i": str(body.investigation_id)},
    )).first() is None:
        raise HTTPException(status_code=422, detail="aoi_version_id is not part of this investigation")

    # Method limit (M03-S1): an analysis needs a small, explicit area, not a city or a scene.
    max_km2 = settings.analysis_max_km2.get(body.operation_name)
    if max_km2 is not None:
        area_km2 = None if not body.aoi_version_id else (await db.execute(text(
            "SELECT ST_Area(geometry::geography) / 1e6 FROM bso.area_of_interest WHERE id = CAST(:a AS uuid)"
        ), {"a": str(body.aoi_version_id)})).scalar_one_or_none()
        if area_km2 is None:
            raise HTTPException(status_code=422, detail=(
                f"{body.operation_name} needs an analysis area (aoi_version_id) of at most {max_km2:g} km²; "
                "set the investigation's area first"))
        if area_km2 > max_km2:
            raise HTTPException(status_code=422, detail=(
                f"the analysis area is {area_km2:,.1f} km²; {body.operation_name} accepts at most {max_km2:g} km². "
                "Discovery works on larger areas; refine the area for analysis"))

    # A numeric comparison runs only between compatible quantities (T05): one rule, server side.
    if body.operation_name == "ndvi_difference":
        if len(body.inputs) != 2:
            raise HTTPException(status_code=422, detail="ndvi_difference takes exactly two products")
        a, b = [await compatibility.load_facts(db, str(i.evidence_version_id)) for i in body.inputs]
        verdict = compatibility.evaluate(a, b)["quantitative"]
        if not verdict["allowed"]:
            raise HTTPException(status_code=422, detail={"code": "comparison_incompatible",
                                                         "reasons": verdict["reasons"]})
        if str(body.aoi_version_id) != a.aoi_version_id:
            raise HTTPException(status_code=422, detail="aoi_version_id must be the area the products were computed over")
        # The server, not the client, decides which is earlier: from the source acquisition times.
        earlier, later = sorted([(a.acquired_at or "", body.inputs[0]), (b.acquired_at or "", body.inputs[1])],
                                key=lambda t: t[0])
        body.inputs = [ExperimentInput(evidence_version_id=earlier[1].evidence_version_id, input_role="earlier", input_order=0),
                       ExperimentInput(evidence_version_id=later[1].evidence_version_id, input_role="later", input_order=1)]

    # Compute budget before anything is written (M02-S3).
    admission.require_pixel_budget(await admission.estimate_job_pixels(
        db, [i.evidence_version_id for i in body.inputs], body.aoi_version_id))

    # After the server has fixed any input order (ordered operations).
    cfg_hash = config_hash(
        operation_name=body.operation_name,
        operation_version=body.operation_version,
        parameters=body.parameters,
        input_version_ids=[i.evidence_version_id for i in sorted(body.inputs, key=lambda i: i.input_order)],
        aoi_version_id=body.aoi_version_id,
        ordered=body.operation_name in _ORDERED_INPUTS,
    )

    exp_result = await db.execute(
        text("""
            INSERT INTO bso.processing_experiment
                (name, description, operation_name, operation_version,
                 parameter_set, investigation_id, aoi_version_id, config_hash,
                 parent_experiment_id)
            VALUES (:name, :desc, :op_name, :op_ver,
                    CAST(:params AS jsonb), CAST(:inv_id AS uuid),
                    CAST(:aoi_id AS uuid), :cfg_hash,
                    CAST(:parent_id AS uuid))
            RETURNING id
        """),
        {
            "name": body.name,
            "desc": body.description,
            "op_name": body.operation_name,
            "op_ver": body.operation_version,
            "params": __import__("json").dumps(body.parameters),
            "inv_id": str(body.investigation_id),
            "aoi_id": str(body.aoi_version_id) if body.aoi_version_id else None,
            "cfg_hash": cfg_hash,
            "parent_id": str(body.parent_experiment_id) if body.parent_experiment_id else None,
        },
    )
    experiment_id = str(exp_result.scalar_one())

    for inp in body.inputs:
        await db.execute(
            text("""
                INSERT INTO bso.processing_experiment_input
                    (experiment_id, evidence_version_id, input_role, input_order)
                VALUES (CAST(:exp_id AS uuid), CAST(:ev_id AS uuid), :role, :order)
            """),
            {
                "exp_id": experiment_id,
                "ev_id": str(inp.evidence_version_id),
                "role": inp.input_role,
                "order": inp.input_order,
            },
        )

    return CreateExperimentResponse(experiment_id=experiment_id, config_hash=cfg_hash)


# ---------------------------------------------------------------------------
# POST /api/v1/processing-experiments/{experiment_id}/jobs
# ---------------------------------------------------------------------------

@router.post(
    "/api/v1/processing-experiments/{experiment_id}/jobs",
    response_model=QueueJobResponse,
    status_code=202,
)
async def queue_job(
    experiment_id: UUID,
    db: DbDep,
    actor: ActorDep,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)] = None,
) -> QueueJobResponse:
    await policy.require_child(db, actor, "processing_experiment", experiment_id, "write")
    if not idempotency_key:
        raise HTTPException(status_code=422, detail="Idempotency-Key header is required")

    exp_row = await db.execute(
        text("SELECT id FROM bso.processing_experiment WHERE id = CAST(:id AS uuid)"),
        {"id": str(experiment_id)},
    )
    if exp_row.fetchone() is None:
        raise HTTPException(status_code=404, detail="Experiment not found")

    req_fp = request_fingerprint({"experiment_id": str(experiment_id)})

    # Quotas are per actor and global, never per investigation (investigations are free to
    # create). The advisory lock serialises one actor's concurrent requests for the count.
    # One global lock: the total cap is checked and the job inserted as one step across actors.
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtext('bso-jobs'))"))

    # Idempotency is per experiment: a key never reveals another experiment's jobs.
    existing = await db.execute(
        text("""
            SELECT id, status::text, request_fingerprint
            FROM bso.processing_job
            WHERE experiment_id = CAST(:exp_id AS uuid) AND idempotency_key = :ikey
        """),
        {"exp_id": str(experiment_id), "ikey": idempotency_key},
    )
    existing_row = existing.fetchone()
    if existing_row is not None:
        if existing_row.request_fingerprint != req_fp:
            raise HTTPException(
                status_code=409,
                detail="Idempotency-Key reused with a different request",
            )
        return QueueJobResponse(
            job_id=str(existing_row.id),
            status=existing_row.status,
            was_existing=True,
        )

    active = (await db.execute(text("""
        SELECT count(*) FILTER (WHERE requested_by_actor_id = CAST(:a AS uuid)) AS mine, count(*) AS total
        FROM bso.processing_job WHERE status IN ('QUEUED', 'RUNNING', 'RETRY_WAIT', 'CANCEL_REQUESTED')
          AND created_at > now() - make_interval(hours => CAST(:w AS int))
    """), {"a": str(actor.id), "w": settings.job_quota_window_hours})).one()
    if active.mine >= settings.max_active_jobs_per_actor:
        raise HTTPException(status_code=429, detail="Too many active jobs for this account",
                            headers={"Retry-After": "60"})
    if active.total >= settings.max_active_jobs_total:
        raise HTTPException(status_code=503, detail="Processing queue is full; retry later",
                            headers={"Retry-After": "60"})

    job_result = await db.execute(
        text("""
            INSERT INTO bso.processing_job
                (experiment_id, idempotency_key, request_fingerprint, status, requested_by_actor_id)
            VALUES (CAST(:exp_id AS uuid), :ikey, :fp, 'QUEUED', CAST(:actor AS uuid))
            ON CONFLICT (experiment_id, idempotency_key) DO NOTHING
            RETURNING id, status::text
        """),
        {
            "exp_id": str(experiment_id),
            "ikey": idempotency_key,
            "fp": req_fp,
            "actor": str(actor.id),
        },
    )
    row = job_result.fetchone()
    if row is None:  # a concurrent request with the same key won the insert
        raise HTTPException(status_code=409, detail="Idempotency-Key is already in use; retry to read the job")
    return QueueJobResponse(job_id=str(row.id), status=row.status, was_existing=False)


# ---------------------------------------------------------------------------
# GET /api/v1/processing-jobs/{job_id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/processing-jobs/{job_id}", response_model=JobDetail)
async def get_job(job_id: UUID, db: DbDep, actor: OptionalActorDep) -> JobDetail:
    await policy.require_child(db, actor, "processing_job", job_id)
    job_row = await db.execute(
        text("""
            SELECT id, experiment_id, status::text, attempt_count,
                   lease_generation, error_code, error_detail,
                   created_at::text, started_at::text, finished_at::text
            FROM bso.processing_job
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(job_id)},
    )
    r = job_row.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Job not found")

    attempts_rows = await db.execute(
        text("""
            SELECT id, attempt_number, state::text, worker_id,
                   started_at::text, finished_at::text, failure_code
            FROM bso.processing_attempt
            WHERE processing_job_id = CAST(:job_id AS uuid)
            ORDER BY attempt_number
        """),
        {"job_id": str(job_id)},
    )
    attempts = [
        AttemptSummary(
            id=str(a.id),
            attempt_number=a.attempt_number,
            state=a.state,
            worker_id=a.worker_id,
            started_at=a.started_at,
            finished_at=a.finished_at,
            failure_code=a.failure_code,
        )
        for a in attempts_rows.fetchall()
    ]

    return JobDetail(
        id=str(r.id),
        experiment_id=str(r.experiment_id),
        status=r.status,
        attempt_count=r.attempt_count,
        lease_generation=r.lease_generation,
        error_code=r.error_code,
        error_detail=r.error_detail,
        created_at=r.created_at,
        started_at=r.started_at,
        finished_at=r.finished_at,
        attempts=attempts,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/investigations/{investigation_id}/processing-jobs
# ---------------------------------------------------------------------------

@router.post("/api/v1/processing-jobs/{job_id}/cancel")
async def cancel_job(job_id: UUID, db: DbDep, actor: ActorDep) -> dict[str, str]:
    """A job that has not started is cancelled at once; a running one is asked to stop (its worker
    sees the request at the next heartbeat, kills the run and records CANCELLED under the fence)."""
    await policy.require_child(db, actor, "processing_job", job_id, "write")
    status = await db.scalar(text("""
        UPDATE bso.processing_job
        SET status = CASE WHEN status = 'RUNNING' THEN 'CANCEL_REQUESTED'::bso.processing_job_state
                          ELSE 'CANCELLED'::bso.processing_job_state END,
            finished_at = CASE WHEN status = 'RUNNING' THEN finished_at ELSE now() END,
            lease_owner = CASE WHEN status = 'RUNNING' THEN lease_owner END,
            updated_at = now()
        WHERE id = CAST(:id AS uuid) AND status IN ('QUEUED', 'RETRY_WAIT', 'RUNNING')
        RETURNING status::text
    """), {"id": str(job_id)})
    if status is None:
        raise HTTPException(status_code=409, detail="Job has already finished or is being cancelled")
    return {"job_id": str(job_id), "status": str(status)}


@router.get("/api/v1/investigations/{investigation_id}/processing-jobs")
async def list_investigation_jobs(investigation_id: UUID, db: DbDep, actor: OptionalActorDep, page: PageDep) -> list[dict]:
    await policy.require_investigation(db, actor, investigation_id)
    rows = await db.execute(
        text("""
            SELECT pj.id, pj.status::text, pj.created_at::text,
                   pj.started_at::text, pj.finished_at::text,
                   pj.error_code,
                   pe.id AS experiment_id, pe.name AS experiment_name,
                   pe.operation_name, pe.operation_version, pe.aoi_version_id::text AS aoi_version_id,
                   (SELECT dp.evidence_version_id::text FROM bso.derived_product dp
                      JOIN bso.processing_manifest m ON m.id = dp.processing_manifest_id
                     WHERE m.processing_job_id = pj.id LIMIT 1) AS product_version_id
            FROM bso.processing_job pj
            JOIN bso.processing_experiment pe ON pe.id = pj.experiment_id
            WHERE pe.investigation_id = CAST(:inv AS uuid)
            ORDER BY pj.created_at DESC, pj.id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "inv": str(investigation_id)},
    )
    return [
        {
            "job_id": str(r.id),
            "status": r.status,
            "created_at": r.created_at,
            "started_at": r.started_at,
            "finished_at": r.finished_at,
            "error_code": r.error_code,
            "experiment_id": str(r.experiment_id),
            "experiment_name": r.experiment_name,
            "operation_name": r.operation_name,
            "operation_version": r.operation_version,
            "aoi_version_id": r.aoi_version_id,
            "product_version_id": r.product_version_id,  # the DERIVED_PRODUCT evidence it published, if any
        }
        for r in rows.fetchall()
    ]


# ---------------------------------------------------------------------------
# GET /api/v1/processing-experiments/{experiment_id}/manifest
# ---------------------------------------------------------------------------

async def _latest_manifest(db: Any, experiment_id: UUID) -> Any:
    row = await db.execute(
        text("""
            SELECT pm.id, pm.manifest_content, pm.manifest_checksum,
                   pm.schema_version, pm.published_at::text
            FROM bso.processing_job pj
            JOIN bso.processing_manifest pm ON pm.processing_job_id = pj.id
            WHERE pj.experiment_id = CAST(:exp_id AS uuid)
              AND pj.status = 'SUCCEEDED'
            ORDER BY pm.published_at DESC
            LIMIT 1
        """),
        {"exp_id": str(experiment_id)},
    )
    r = row.fetchone()
    if r is None:
        raise HTTPException(
            status_code=404,
            detail="No successful manifest for this experiment yet",
        )
    return r


@router.get("/api/v1/processing-experiments/{experiment_id}/manifest")
async def get_manifest(experiment_id: UUID, db: DbDep, actor: OptionalActorDep) -> dict[str, Any]:
    await policy.require_child(db, actor, "processing_experiment", experiment_id)
    r = await _latest_manifest(db, experiment_id)
    return {
        "manifest_id": str(r.id),
        "schema_version": r.schema_version,
        "checksum": r.manifest_checksum,
        "published_at": r.published_at,
        "manifest": r.manifest_content,
    }


# ---------------------------------------------------------------------------
# GET /api/v1/processing-experiments/{experiment_id}/tiles/{z}/{x}/{y}.png  (M02-S4)
# ---------------------------------------------------------------------------
# The browser never names a raster: the experiment id is the opaque handle, the object comes
# from the stored manifest, and only objects in our products bucket are rendered, with fixed
# parameters. TiTiler sits on an internal network with no egress and no published port.

_OBJECT_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,500}\.tif")
# Fixed render parameters per operation, never from the request. NDVI: its range and a colormap
# (M05 owns styling). Source preview: the provider's 8-bit RGB as stored, no stretch of ours.
_RENDER: dict[str, dict[str, str]] = {
    "sentinel2_ndvi": {"rescale": "-1,1", "colormap_name": "rdylgn"},
    "landsat_ndvi": {"rescale": "-1,1", "colormap_name": "rdylgn"},
    "ndvi_difference": {"rescale": "-0.5,0.5", "colormap_name": "rdbu"},
    "source_preview": {},
    # Classes 1..6 (worker missingness.CLASSES), Okabe-Ito colours: outside footprint grey, nodata
    # black, obscured sky blue, invalid orange, unknown purple, valid green. 0 (not in the area) is clear.
    "missingness": {"colormap": '{"1":[153,153,153,255],"2":[0,0,0,255],"3":[86,180,233,255],"4":[230,159,0,255],"5":[204,121,167,255],"6":[0,158,115,255]}'},
}


def _render_params(manifest: Any) -> dict[str, str]:
    name = ((manifest or {}).get("operation") or {}).get("name")
    if name == "replay":  # a replay's raster is the re-run of its original operation
        name = (((manifest.get("method") or {}).get("replay") or {}).get("operation") or {}).get("name")
    if name not in _RENDER:
        log.warning("no render rule for operation %r; tile refused", name)
        raise HTTPException(status_code=502, detail="Raster unavailable")
    return _RENDER[name]


def _product_uri(manifest: Any) -> str:
    """The stored output URI if it names an object in the products bucket, else a 502."""
    uri = ((manifest or {}).get("output") or {}).get("s3_uri")
    prefix = f"s3://{settings.products_bucket}/"
    key = uri[len(prefix):] if isinstance(uri, str) and uri.startswith(prefix) else ""
    if not _OBJECT_KEY.fullmatch(key) or ".." in key.split("/"):
        log.warning("manifest output is not a products-bucket object; tile refused")
        raise HTTPException(status_code=502, detail="Raster unavailable")
    return f"{prefix}{key}"


@router.get(
    "/api/v1/processing-experiments/{experiment_id}/tiles/{z}/{x}/{y}.png",
    dependencies=[admission.rate_limit("tiles", lambda: admission.Limit(
        settings.tiles_per_minute, settings.tiles_per_minute // 4))],
    response_class=Response,
)
async def get_tile(
    experiment_id: UUID,
    z: Annotated[int, Path(ge=0, le=22)],
    x: Annotated[int, Path(ge=0)],
    y: Annotated[int, Path(ge=0)],
    actor: OptionalActorDep,
) -> Response:
    if x >= 2**z or y >= 2**z:
        raise HTTPException(status_code=422, detail="tile outside the zoom level")
    # Own short session, closed before the tiler call: a map pan fans out dozens of tiles, and
    # holding a pooled connection per tile would starve every other endpoint (S4 review M2).
    async with async_session_factory() as db:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with db.begin():
            await policy.require_child(db, actor, "processing_experiment", experiment_id)
            manifest = (await _latest_manifest(db, experiment_id)).manifest_content
            uri, render = _product_uri(manifest), _render_params(manifest)
    if not settings.tiler_url:
        raise HTTPException(status_code=503, detail="Raster tiles are not configured")
    global _tiles_inflight
    if _tiles_inflight >= settings.max_tiler_concurrency:
        raise HTTPException(status_code=503, detail="Raster tiles are busy; retry shortly",
                            headers={"Retry-After": "1", "Cache-Control": "no-store"})
    _tiles_inflight += 1
    try:
        resp = await fetch_tile(f"{settings.tiler_url.rstrip('/')}/cog/tiles/WebMercatorQuad/{z}/{x}/{y}.png",
                                {"url": uri, **render})
    finally:
        _tiles_inflight -= 1
    # Restricted imagery must never sit in a shared cache: every tile is private and unstored.
    headers = {"Cache-Control": "private, no-store", "Vary": "Authorization"}
    if resp.status_code == 404:  # outside the raster's bounds
        return Response(status_code=204, headers=headers)
    if resp.status_code != 200 or resp.headers.get("content-type") != "image/png":
        log.warning("tiler answered %s for an experiment tile", resp.status_code)
        raise HTTPException(status_code=502, detail="Raster unavailable")
    return Response(content=resp.content, media_type="image/png", headers=headers)


@router.get(
    "/api/v1/processing-experiments/{experiment_id}/point/{lon}/{lat}",
    dependencies=[admission.rate_limit("tiles", lambda: admission.Limit(
        settings.tiles_per_minute, settings.tiles_per_minute // 4))],
)
async def get_point(
    experiment_id: UUID,
    lon: Annotated[float, Path(ge=-180, le=180)],
    lat: Annotated[float, Path(ge=-85.06, le=85.06)],
    actor: OptionalActorDep,
) -> dict[str, Any]:
    """Pixel inspection: the published product's value at one point. None means no valid value
    there (masked, outside the area, or outside the raster): never read as zero (invariant 1)."""
    async with async_session_factory() as db:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with db.begin():
            await policy.require_child(db, actor, "processing_experiment", experiment_id)
            manifest = (await _latest_manifest(db, experiment_id)).manifest_content
            uri = _product_uri(manifest)
    if not settings.tiler_url:
        raise HTTPException(status_code=503, detail="Raster tiles are not configured")
    global _tiles_inflight
    if _tiles_inflight >= settings.max_tiler_concurrency:
        raise HTTPException(status_code=503, detail="Raster tiles are busy; retry shortly", headers={"Retry-After": "1"})
    _tiles_inflight += 1
    try:
        resp = await fetch_tile(f"{settings.tiler_url.rstrip('/')}/cog/point/{lon},{lat}", {"url": uri})
    finally:
        _tiles_inflight -= 1
    answer: dict[str, Any] = {"lon": lon, "lat": lat, "inside_raster": False, "value": None}
    if resp.status_code == 500 and "outside dataset bounds" in resp.text:
        return answer
    if resp.status_code != 200:
        log.warning("tiler answered %s for a point query", resp.status_code)
        raise HTTPException(status_code=502, detail="Raster unavailable")
    values = json.loads(resp.text).get("values") or [None]  # json.loads accepts the tiler's NaN
    v = values[0]
    answer.update(inside_raster=True, value=float(v) if isinstance(v, (int, float)) and math.isfinite(v) else None)
    return answer


_tiles_inflight = 0
_tiler_client: httpx.AsyncClient | None = None


async def fetch_tile(url: str, params: dict[str, str]) -> httpx.Response:
    """One request to the internal tiler over a shared client (no redirects, no proxy environment)."""
    global _tiler_client
    if _tiler_client is None:
        _tiler_client = httpx.AsyncClient(timeout=15, follow_redirects=False, trust_env=False)
    try:
        return await _tiler_client.get(url, params=params)
    except httpx.HTTPError as exc:
        log.warning("tiler unreachable: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Raster unavailable") from exc


@router.get("/api/v1/evidence-versions/{version_id}/compatibility/{other_version_id}")
async def check_compatibility(version_id: UUID, other_version_id: UUID, db: DbDep,
                              actor: OptionalActorDep) -> dict[str, Any]:
    """Can these two evidence versions be compared numerically, and if not, why not (T05)."""
    a, b = version_id, other_version_id
    for v in (a, b):
        await policy.require_evidence_version(db, actor, v)
    fa, fb = [await compatibility.load_facts(db, str(v)) for v in (a, b)]
    return compatibility.evaluate(fa, fb)


# Operations whose published results can be replayed (worker ops._REPLAYABLE).
_REPLAYABLE = {("sentinel2_ndvi", "2.0.0"), ("landsat_ndvi", "1.0.0"), ("ndvi_difference", "1.0.0"), ("missingness", "1.0.0")}


@router.post("/api/v1/processing-experiments/{experiment_id}/replay", response_model=CreateExperimentResponse,
             status_code=201, dependencies=[admission.rate_limit("experiments", lambda: admission.Limit(30, 10))])
async def create_replay(experiment_id: UUID, db: DbDep, actor: ActorDep) -> CreateExperimentResponse:
    """A replay experiment (T34): same inputs and area, parent = the replayed experiment. Queue it
    like any experiment; the worker pins inputs to the recorded versions and compares results."""
    row = (await db.execute(text("""
        SELECT x.investigation_id, x.operation_name, x.operation_version, x.aoi_version_id, x.name,
               EXISTS (SELECT 1 FROM bso.processing_job j WHERE j.experiment_id = x.id AND j.status = 'SUCCEEDED')
                 AS published
        FROM bso.processing_experiment x WHERE x.id = CAST(:id AS uuid)
    """), {"id": str(experiment_id)})).first()
    if row is None:
        raise policy.not_found()
    await policy.require_investigation(db, actor, row.investigation_id, "write")
    if (row.operation_name, row.operation_version) not in _REPLAYABLE:
        raise HTTPException(status_code=422, detail=f"{row.operation_name} {row.operation_version} cannot be replayed")
    if not row.published:
        raise HTTPException(status_code=422, detail="nothing to replay: the experiment has no published result")
    inputs = (await db.execute(text("""
        SELECT evidence_version_id, input_role, input_order FROM bso.processing_experiment_input
        WHERE experiment_id = CAST(:id AS uuid) ORDER BY input_order, evidence_version_id
    """), {"id": str(experiment_id)})).fetchall()
    cfg_hash = config_hash(operation_name="replay", operation_version="1.0.0", parameters={"of": str(experiment_id)},
                           input_version_ids=[i.evidence_version_id for i in inputs], aoi_version_id=row.aoi_version_id)
    new_id = str((await db.execute(text("""
        INSERT INTO bso.processing_experiment (name, operation_name, operation_version, parameter_set,
                                               investigation_id, aoi_version_id, config_hash, parent_experiment_id)
        VALUES (:name, 'replay', '1.0.0', '{}'::jsonb, CAST(:inv AS uuid), CAST(:aoi AS uuid), :h, CAST(:parent AS uuid))
        RETURNING id
    """), {"name": f"Replay of {row.name}"[:200], "inv": str(row.investigation_id),
           "aoi": str(row.aoi_version_id) if row.aoi_version_id else None, "h": cfg_hash,
           "parent": str(experiment_id)})).scalar_one())
    for i in inputs:
        await db.execute(text("""
            INSERT INTO bso.processing_experiment_input (experiment_id, evidence_version_id, input_role, input_order)
            VALUES (CAST(:e AS uuid), CAST(:v AS uuid), :r, :o)
        """), {"e": new_id, "v": str(i.evidence_version_id), "r": i.input_role, "o": i.input_order})
    return CreateExperimentResponse(experiment_id=new_id, config_hash=cfg_hash)

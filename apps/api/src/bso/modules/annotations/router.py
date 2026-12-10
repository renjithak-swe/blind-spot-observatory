"""Annotation API.

E23-001: POST /api/v1/investigations/{id}/annotations — create annotation
E23-002: GET  /api/v1/investigations/{id}/annotations — list annotations

Annotation types: SPATIAL (with GeoJSON bbox), TEMPORAL (time range),
WHOLE_DATASET (applies to entire evidence version), PROCESSING (assumption/method note).

SQL note: use CAST(:p AS type); never :p::type (asyncpg positional param conflict).
"""

from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy import text

from bso import admission, policy
from bso.admission import PageDep
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep

log = logging.getLogger(__name__)
router = APIRouter(tags=["annotations"])

_ANNOTATION_TYPES = {"SPATIAL", "TEMPORAL", "WHOLE_DATASET", "PROCESSING"}
_EPISTEMIC_CLASSES = {"EMPIRICAL", "INFERRED", "SITUATED", "SPECULATIVE"}




class CreateAnnotationRequest(BaseModel):
    annotation_type: str
    epistemic_class: str = "EMPIRICAL"
    description: str
    geometry_geojson: dict | None = None   # GeoJSON Polygon/bbox for SPATIAL
    temporal_start: str | None = None      # ISO 8601
    temporal_end: str | None = None
    evidence_version_id: str | None = None

    @field_validator("geometry_geojson")
    @classmethod
    def admissible_geometry(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        return None if v is None else admission.validate_aoi(v)  # vertex, size and validity bounds, canonical form

    @field_validator("temporal_start", "temporal_end")
    @classmethod
    def iso_instant(cls, v: str | None) -> str | None:
        if v is not None:
            admission.parse_instant(v)  # ValueError becomes a 422, not a 500
        return v

    @field_validator("annotation_type")
    @classmethod
    def valid_type(cls, v: str) -> str:
        if v not in _ANNOTATION_TYPES:
            raise ValueError(f"annotation_type must be one of {sorted(_ANNOTATION_TYPES)}")
        return v

    @field_validator("epistemic_class")
    @classmethod
    def valid_epistemic(cls, v: str) -> str:
        if v not in _EPISTEMIC_CLASSES:
            raise ValueError(f"epistemic_class must be one of {sorted(_EPISTEMIC_CLASSES)}")
        return v


class AnnotationSummary(BaseModel):
    id: str
    annotation_type: str
    epistemic_class: str
    description: str
    has_geometry: bool
    geometry_geojson: str | None
    temporal_start: str | None
    temporal_end: str | None
    evidence_version_id: str | None
    created_at: str


@router.post("/api/v1/investigations/{investigation_id}/annotations", status_code=201)
async def create_annotation(
    investigation_id: UUID,
    body: CreateAnnotationRequest,
    db: DbDep,
    actor: ActorDep,
) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "write")

    from datetime import datetime
    t_start = datetime.fromisoformat(body.temporal_start.replace("Z", "+00:00")) if body.temporal_start else None
    t_end = datetime.fromisoformat(body.temporal_end.replace("Z", "+00:00")) if body.temporal_end else None

    if t_start and t_end and t_end < t_start:
        raise HTTPException(status_code=422, detail="temporal_end must be >= temporal_start")

    if body.evidence_version_id:
        await policy.require_evidence_version_in(db, body.evidence_version_id, investigation_id)

    params: dict = {
        "inv_id": str(investigation_id),
        "atype": body.annotation_type,
        "epi": body.epistemic_class,
        "desc": body.description,
        "ts": t_start,
        "te": t_end,
        "ev_id": body.evidence_version_id,
        "owner": str(actor.id),
    }

    if body.geometry_geojson:
        params["geom"] = json.dumps(body.geometry_geojson)
        row = (await db.execute(
            text("""
                INSERT INTO bso.annotation
                    (investigation_id, annotation_type, epistemic_class, description,
                     geometry, temporal_start, temporal_end, evidence_version_id, owner_actor_id)
                VALUES (CAST(:inv_id AS uuid), :atype,
                        CAST(:epi AS bso.epistemic_class), :desc,
                        ST_GeomFromGeoJSON(:geom), :ts, :te,
                        CAST(:ev_id AS uuid), CAST(:owner AS uuid))
                RETURNING id, created_at::text
            """),
            params,
        )).fetchone()
    else:
        row = (await db.execute(
            text("""
                INSERT INTO bso.annotation
                    (investigation_id, annotation_type, epistemic_class, description,
                     temporal_start, temporal_end, evidence_version_id, owner_actor_id)
                VALUES (CAST(:inv_id AS uuid), :atype,
                        CAST(:epi AS bso.epistemic_class), :desc,
                        :ts, :te, CAST(:ev_id AS uuid), CAST(:owner AS uuid))
                RETURNING id, created_at::text
            """),
            params,
        )).fetchone()

    return {"annotation_id": str(row.id), "created_at": row.created_at}


@router.get("/api/v1/investigations/{investigation_id}/annotations")
async def list_annotations(
    investigation_id: UUID,
    db: DbDep, actor: OptionalActorDep,
    page: PageDep,
) -> list[AnnotationSummary]:
    await policy.require_investigation(db, actor, investigation_id, "read")
    rows = (await db.execute(
        text("""
            SELECT id, annotation_type,
                   epistemic_class::text, description,
                   geometry IS NOT NULL AS has_geometry,
                   ST_AsGeoJSON(geometry) AS geometry_geojson,
                   temporal_start::text, temporal_end::text,
                   evidence_version_id::text,
                   created_at::text
            FROM bso.annotation
            WHERE investigation_id = CAST(:inv_id AS uuid)
            ORDER BY created_at DESC, id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "inv_id": str(investigation_id)},
    )).fetchall()

    return [
        AnnotationSummary(
            id=str(r.id),
            annotation_type=r.annotation_type,
            epistemic_class=r.epistemic_class,
            description=r.description,
            has_geometry=r.has_geometry,
            geometry_geojson=r.geometry_geojson,
            temporal_start=r.temporal_start,
            temporal_end=r.temporal_end,
            evidence_version_id=r.evidence_version_id,
            created_at=r.created_at,
        )
        for r in rows
    ]

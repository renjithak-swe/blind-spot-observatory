"""Investigation read API — E07/E13.

GET /api/v1/investigations              — list all investigations
GET /api/v1/investigations/{id}         — investigation detail with question and AOI summary
GET /api/v1/investigations/{id}/evidence — evidence items linked to investigation
GET /api/v1/investigations/{id}/questions — original questions + CHALLENGE-contribution alternatives
"""

from __future__ import annotations

import json
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bso.auth import ContributorDep, StewardDep
from bso.db.session import async_session_factory

router = APIRouter(tags=["investigations"])


async def get_db() -> AsyncSession:  # type: ignore[return]
    async with async_session_factory() as session:
        async with session.begin():
            yield session


DbDep = Annotated[AsyncSession, Depends(get_db)]


class CreateInvestigationRequest(BaseModel):
    slug: str
    title: str
    questions: list[str] = []
    status: str = "DRAFT"


class SetAoiRequest(BaseModel):
    name: str
    geojson: dict  # GeoJSON Polygon or MultiPolygon


class InvestigationSummary(BaseModel):
    id: str
    slug: str
    title: str
    status: str
    created_at: str
    primary_question: str | None = None


class AoiSummary(BaseModel):
    id: str
    version_number: int
    geometry_type: str | None
    geometry_geojson: str | None


class InvestigationDetail(BaseModel):
    id: str
    slug: str
    title: str
    status: str
    created_at: str
    updated_at: str
    questions: list[dict]
    aoi: AoiSummary | None


class EvidenceSummary(BaseModel):
    id: str
    title: str
    evidence_kind: str
    epistemic_class: str
    version_count: int


@router.post("/api/v1/investigations", status_code=201)
async def create_investigation(body: CreateInvestigationRequest, db: DbDep, actor: ContributorDep) -> dict[str, Any]:
    _valid_statuses = {"DRAFT", "ACTIVE"}
    if body.status not in _valid_statuses:
        from fastapi import HTTPException as _HTTPException
        raise _HTTPException(status_code=422, detail="status must be DRAFT or ACTIVE")

    result = await db.execute(
        text("""
            INSERT INTO bso.investigation (slug, title, status, owner_actor_id)
            VALUES (:slug, :title, :status, CAST(:owner AS uuid))
            RETURNING id, created_at::text
        """),
        {"slug": body.slug, "title": body.title, "status": body.status, "owner": str(actor.id)},
    )
    row = result.fetchone()
    inv_id = str(row.id)

    for i, q in enumerate(body.questions, start=1):
        await db.execute(
            text("""
                INSERT INTO bso.investigation_question (investigation_id, question_text, version_number)
                VALUES (CAST(:inv AS uuid), :q, :vn)
            """),
            {"inv": inv_id, "q": q, "vn": i},
        )

    return {"investigation_id": inv_id, "created_at": row.created_at}


@router.get("/api/v1/investigations", response_model=list[InvestigationSummary])
async def list_investigations(db: DbDep) -> list[InvestigationSummary]:
    rows = await db.execute(
        text("""
            SELECT i.id, i.slug, i.title, i.status, i.created_at::text,
                   q.question_text AS primary_question
            FROM bso.investigation i
            LEFT JOIN bso.investigation_question q
              ON q.investigation_id = i.id AND q.version_number = 1
            WHERE i.status != 'ARCHIVED'
            ORDER BY i.created_at DESC
        """),
    )
    return [
        InvestigationSummary(
            id=str(r.id), slug=r.slug, title=r.title,
            status=r.status, created_at=r.created_at,
            primary_question=r.primary_question,
        )
        for r in rows.fetchall()
    ]


@router.get("/api/v1/investigations/{investigation_id}", response_model=InvestigationDetail)
async def get_investigation(investigation_id: UUID, db: DbDep) -> InvestigationDetail:
    result = await db.execute(
        text("""
            SELECT id, slug, title, status, created_at::text, updated_at::text
            FROM bso.investigation
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(investigation_id)},
    )
    r = result.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Investigation not found")

    questions_rows = await db.execute(
        text("""
            SELECT id, question_text, created_at::text
            FROM bso.investigation_question
            WHERE investigation_id = CAST(:inv AS uuid)
            ORDER BY created_at
        """),
        {"inv": str(investigation_id)},
    )

    aoi_row = await db.execute(
        text("""
            SELECT av.id, av.version_number,
                   ST_GeometryType(av.geometry) AS geometry_type,
                   ST_AsGeoJSON(av.geometry) AS geometry_geojson
            FROM bso.area_of_interest av
            WHERE av.investigation_id = CAST(:inv AS uuid)
            ORDER BY av.version_number DESC
            LIMIT 1
        """),
        {"inv": str(investigation_id)},
    )
    aoi = aoi_row.fetchone()

    return InvestigationDetail(
        id=str(r.id), slug=r.slug, title=r.title, status=r.status,
        created_at=r.created_at, updated_at=r.updated_at,
        questions=[
            {"id": str(q.id), "question_text": q.question_text, "created_at": q.created_at}
            for q in questions_rows.fetchall()
        ],
        aoi=AoiSummary(
            id=str(aoi.id),
            version_number=aoi.version_number,
            geometry_type=aoi.geometry_type,
            geometry_geojson=aoi.geometry_geojson,
        ) if aoi else None,
    )


@router.get("/api/v1/investigations/{investigation_id}/evidence", response_model=list[EvidenceSummary])
async def list_investigation_evidence(investigation_id: UUID, db: DbDep) -> list[EvidenceSummary]:
    inv = await db.execute(
        text("SELECT id FROM bso.investigation WHERE id = CAST(:id AS uuid)"),
        {"id": str(investigation_id)},
    )
    if inv.fetchone() is None:
        raise HTTPException(status_code=404, detail="Investigation not found")

    rows = await db.execute(
        text("""
            SELECT e.id, e.title, e.evidence_kind, e.epistemic_class,
                   COUNT(ev.id) AS version_count
            FROM bso.investigation_evidence ie
            JOIN bso.evidence e ON e.id = ie.evidence_id
            LEFT JOIN bso.evidence_version ev ON ev.evidence_id = e.id
            WHERE ie.investigation_id = CAST(:inv AS uuid)
            GROUP BY e.id, e.title, e.evidence_kind, e.epistemic_class
            ORDER BY e.title
        """),
        {"inv": str(investigation_id)},
    )
    return [
        EvidenceSummary(
            id=str(r.id), title=r.title,
            evidence_kind=r.evidence_kind, epistemic_class=r.epistemic_class,
            version_count=r.version_count,
        )
        for r in rows.fetchall()
    ]


@router.get("/api/v1/investigations/{investigation_id}/questions")
async def list_investigation_questions(investigation_id: UUID, db: DbDep) -> dict[str, Any]:
    inv = await db.execute(
        text("SELECT id FROM bso.investigation WHERE id = CAST(:id AS uuid)"),
        {"id": str(investigation_id)},
    )
    if inv.fetchone() is None:
        raise HTTPException(status_code=404, detail="Investigation not found")

    q_rows = (await db.execute(
        text("""
            SELECT id, question_text, created_at::text
            FROM bso.investigation_question
            WHERE investigation_id = CAST(:inv AS uuid)
            ORDER BY version_number
        """),
        {"inv": str(investigation_id)},
    )).fetchall()

    # jsonb_exists() avoids the ? operator which conflicts with asyncpg positional params
    # Withdrawn/partially-withdrawn alternatives are excluded; speculative ones are shown
    c_rows = (await db.execute(
        text("""
            SELECT id, content, epistemic_class::text, review_state::text, status
            FROM bso.contribution
            WHERE investigation_id = CAST(:inv AS uuid)
              AND contribution_type = 'CHALLENGE'
              AND jsonb_exists(content, 'alternative_question')
              AND status NOT IN ('WITHDRAWN', 'PARTIALLY_WITHDRAWN')
            ORDER BY created_at
        """),
        {"inv": str(investigation_id)},
    )).fetchall()

    alternatives = []
    for r in c_rows:
        content = r.content if isinstance(r.content, dict) else json.loads(r.content)
        alternatives.append({
            "contribution_id": str(r.id),
            "alternative_question": content.get("alternative_question"),
            "rationale": content.get("rationale"),
            "epistemic_class": r.epistemic_class,
            "review_state": r.review_state,
            "status": r.status,
        })

    return {
        "original": [
            {"question_id": str(r.id), "text": r.question_text, "created_at": r.created_at}
            for r in q_rows
        ],
        "alternatives": alternatives,
    }


# ---------------------------------------------------------------------------
# DELETE /api/v1/investigations/{id}  — soft-delete (ARCHIVED), steward only
# ---------------------------------------------------------------------------

@router.delete("/api/v1/investigations/{investigation_id}", status_code=204)
async def delete_investigation(
    investigation_id: UUID,
    db: DbDep,
    _: StewardDep,
) -> None:
    result = await db.execute(
        text("SELECT id FROM bso.investigation WHERE id = CAST(:id AS uuid)"),
        {"id": str(investigation_id)},
    )
    if result.fetchone() is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    await db.execute(
        text("UPDATE bso.investigation SET status = 'ARCHIVED', updated_at = now() WHERE id = CAST(:id AS uuid)"),
        {"id": str(investigation_id)},
    )


# ---------------------------------------------------------------------------
# PATCH /api/v1/investigations/{id}/status
# ---------------------------------------------------------------------------

@router.patch("/api/v1/investigations/{investigation_id}/status", status_code=200)
async def update_investigation_status(
    investigation_id: UUID,
    db: DbDep,
    _: ContributorDep,
    status: str,
) -> dict:
    _valid = {"DRAFT", "ACTIVE", "UNDER_REVIEW", "ARCHIVED"}
    if status not in _valid:
        raise HTTPException(status_code=422, detail=f"status must be one of {sorted(_valid)}")
    result = await db.execute(
        text("SELECT id FROM bso.investigation WHERE id = CAST(:id AS uuid)"),
        {"id": str(investigation_id)},
    )
    if result.fetchone() is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    await db.execute(
        text("UPDATE bso.investigation SET status = :status, updated_at = now() WHERE id = CAST(:id AS uuid)"),
        {"id": str(investigation_id), "status": status},
    )
    return {"status": status}


# ---------------------------------------------------------------------------
# POST /api/v1/investigations/{id}/aoi
# ---------------------------------------------------------------------------

@router.post("/api/v1/investigations/{investigation_id}/aoi", status_code=201)
async def set_investigation_aoi(
    investigation_id: UUID,
    body: SetAoiRequest,
    db: DbDep,
    _: ContributorDep,
) -> dict[str, Any]:
    inv = await db.execute(
        text("SELECT id FROM bso.investigation WHERE id = CAST(:id AS uuid)"),
        {"id": str(investigation_id)},
    )
    if inv.fetchone() is None:
        raise HTTPException(status_code=404, detail="Investigation not found")

    ver_row = await db.execute(
        text("""
            SELECT COALESCE(MAX(version_number), 0) + 1 AS next_ver
            FROM bso.area_of_interest
            WHERE investigation_id = CAST(:inv AS uuid)
        """),
        {"inv": str(investigation_id)},
    )
    next_ver = ver_row.fetchone().next_ver

    result = await db.execute(
        text("""
            INSERT INTO bso.area_of_interest (investigation_id, version_number, name, geometry)
            VALUES (
                CAST(:inv AS uuid),
                :ver,
                :name,
                ST_Multi(ST_GeomFromGeoJSON(:geom))
            )
            RETURNING id, version_number
        """),
        {
            "inv": str(investigation_id),
            "ver": next_ver,
            "name": body.name[:255],
            "geom": json.dumps(body.geojson),
        },
    )
    row = result.fetchone()
    return {"aoi_id": str(row.id), "version_number": row.version_number}

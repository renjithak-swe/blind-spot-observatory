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

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text

from bso import admission, policy
from bso.admission import PageDep
from bso.auth import ActorDep, ContributorDep, OptionalActorDep
from bso.db.session import DbDep

router = APIRouter(tags=["investigations"])




class CreateInvestigationRequest(BaseModel):
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
    title: str = Field(min_length=1, max_length=300)
    questions: list[Annotated[str, Field(min_length=1, max_length=2000)]] = Field(default_factory=list, max_length=20)
    status: str = "DRAFT"


class SetAoiRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    geojson: dict[str, Any]  # GeoJSON Polygon or MultiPolygon

    @field_validator("geojson")
    @classmethod
    def admissible(cls, v: dict[str, Any]) -> dict[str, Any]:
        return admission.validate_aoi(v, polygonal=True)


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


@router.post("/api/v1/investigations", status_code=201,
             dependencies=[admission.rate_limit("investigations", lambda: admission.Limit(30, 10))])
async def create_investigation(body: CreateInvestigationRequest, db: DbDep, actor: ContributorDep) -> dict[str, Any]:
    _valid_statuses = {"DRAFT", "ACTIVE"}
    if body.status not in _valid_statuses:
        from fastapi import HTTPException as _HTTPException
        raise _HTTPException(status_code=422, detail="status must be DRAFT or ACTIVE")

    result = await db.execute(
        text("""
            INSERT INTO bso.investigation (slug, title, status, owner_actor_id)
            VALUES (:slug, :title, :status, CAST(:owner AS uuid))
            ON CONFLICT (slug) DO NOTHING
            RETURNING id, created_at::text
        """),
        {"slug": body.slug, "title": body.title, "status": body.status, "owner": str(actor.id)},
    )
    row = result.fetchone()
    if row is None:
        # shortcut: slugs are globally unique, so a taken slug is visible as a 409 (no other data);
        # server-generated slugs would remove this, when M03 revisits investigation creation.
        raise HTTPException(status_code=409, detail="slug is not available")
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
async def list_investigations(db: DbDep, actor: OptionalActorDep, page: PageDep) -> list[InvestigationSummary]:
    rows = await db.execute(
        text(f"""
            SELECT i.id, i.slug, i.title, i.status, i.created_at::text,
                   q.question_text AS primary_question
            FROM bso.investigation i
            LEFT JOIN bso.investigation_question q
              ON q.investigation_id = i.id AND q.version_number = 1
            WHERE i.status != 'ARCHIVED' AND {policy.investigation_visible("i")}
            ORDER BY i.created_at DESC, i.id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**policy.params(actor), **page.params()},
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
async def get_investigation(investigation_id: UUID, db: DbDep, actor: OptionalActorDep) -> InvestigationDetail:
    await policy.require_investigation(db, actor, investigation_id, "read")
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
            SELECT id, question_text, requirements, created_at::text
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
async def list_investigation_evidence(investigation_id: UUID, db: DbDep, actor: OptionalActorDep, page: PageDep) -> list[EvidenceSummary]:
    await policy.require_investigation(db, actor, investigation_id, "read")

    rows = await db.execute(
        text("""
            SELECT e.id, e.title, e.evidence_kind, e.epistemic_class,
                   COUNT(ev.id) AS version_count
            FROM bso.investigation_evidence ie
            JOIN bso.evidence e ON e.id = ie.evidence_id
            LEFT JOIN bso.investigation_evidence_version iev
                   ON iev.investigation_id = ie.investigation_id
                  AND iev.evidence_version_id IN (SELECT id FROM bso.evidence_version WHERE evidence_id = e.id)
            LEFT JOIN bso.evidence_version ev ON ev.id = iev.evidence_version_id
            WHERE ie.investigation_id = CAST(:inv AS uuid)
            GROUP BY e.id, e.title, e.evidence_kind, e.epistemic_class
            ORDER BY e.title, e.id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "inv": str(investigation_id)},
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
async def list_investigation_questions(investigation_id: UUID, db: DbDep, actor: OptionalActorDep) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "read")

    q_rows = (await db.execute(
        text("""
            SELECT id, question_text, requirements, created_at::text
            FROM bso.investigation_question
            WHERE investigation_id = CAST(:inv AS uuid)
            ORDER BY version_number
        """),
        {"inv": str(investigation_id)},
    )).fetchall()

    # jsonb_exists() avoids the ? operator which conflicts with asyncpg positional params
    # Withdrawn/partially-withdrawn alternatives are excluded; speculative ones are shown
    c_rows = (await db.execute(
        text(f"""
            SELECT c.id, c.content, c.epistemic_class::text, c.review_state::text, c.status
            FROM bso.contribution c
            WHERE c.investigation_id = CAST(:inv AS uuid)
              AND c.contribution_type = 'CHALLENGE'
              AND jsonb_exists(c.content, 'alternative_question')
              AND c.status NOT IN ('WITHDRAWN', 'PARTIALLY_WITHDRAWN')
              AND {policy.contribution_visible("c")}
            ORDER BY c.created_at
        """),
        {"inv": str(investigation_id), **policy.params(actor)},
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
            {"question_id": str(r.id), "text": r.question_text, "requirements": r.requirements, "created_at": r.created_at}
            for r in q_rows
        ],
        "alternatives": alternatives,
    }


# ---------------------------------------------------------------------------
# DELETE /api/v1/investigations/{id}  — soft-delete (ARCHIVED), owner only
# ---------------------------------------------------------------------------

@router.delete("/api/v1/investigations/{investigation_id}", status_code=204)
async def delete_investigation(
    investigation_id: UUID,
    db: DbDep,
    actor: ActorDep,
) -> None:
    await policy.require_investigation(db, actor, investigation_id, "own", lock=True)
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
    actor: ActorDep,
    status: str,
) -> dict:
    _valid = {"DRAFT", "ACTIVE", "UNDER_REVIEW", "ARCHIVED"}
    if status not in _valid:
        raise HTTPException(status_code=422, detail=f"status must be one of {sorted(_valid)}")
    await policy.require_investigation(db, actor, investigation_id, "write", lock=True)
    current = (await db.execute(text("SELECT status FROM bso.investigation WHERE id = CAST(:id AS uuid)"),
                                {"id": str(investigation_id)})).scalar_one()
    if "ARCHIVED" in (status, current):  # archiving and restoring are owner-only, like DELETE
        await policy.require_investigation(db, actor, investigation_id, "own")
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
    actor: ActorDep,
) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "write")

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

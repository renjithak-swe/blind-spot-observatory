"""M07: question requirements (Question Lab) and deterministic ways-of-knowing recommendations.

No AI. Six distinct groups, each saying what it is: what exists here, what is only potentially
relevant, what is not connected, what needs fieldwork, who could be invited, what is unresolved.
Nothing is invented: a method is never reported as available data.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text

from bso import policy
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep
from bso.modules.capabilities.registry import Entry, availability, load_registry
from bso.modules.catalogue.router import ProvidersConfigDep

router = APIRouter(tags=["ways-of-knowing"])


class Requirements(BaseModel):
    """All optional. They shape recommendations; they never rewrite the person's wording."""
    place: str | None = Field(default=None, max_length=200)
    time: str | None = Field(default=None, max_length=200)
    observable_property: str | None = Field(default=None, max_length=60)
    scale: str | None = Field(default=None, max_length=120)
    missing_evidence: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(default_factory=list, max_length=10)


class QuestionVersionRequest(BaseModel):
    question_text: str = Field(..., min_length=1, max_length=2000)
    requirements: Requirements | None = None


@router.post("/api/v1/investigations/{investigation_id}/questions", status_code=201)
async def add_question_version(investigation_id: UUID, body: QuestionVersionRequest, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "write", lock=True)
    req = body.requirements
    if req and req.observable_property and req.observable_property not in load_registry().properties:
        raise HTTPException(status_code=422, detail=f"unknown observable property {req.observable_property!r}")
    row = (await db.execute(
        text("""
            INSERT INTO bso.investigation_question (investigation_id, question_text, version_number, requirements)
            SELECT CAST(:inv AS uuid), :q, COALESCE(MAX(version_number), 0) + 1, CAST(:req AS jsonb)
            FROM bso.investigation_question WHERE investigation_id = CAST(:inv AS uuid)
            RETURNING id, version_number
        """),
        {"inv": str(investigation_id), "q": body.question_text, "req": req.model_dump_json() if req else None},
    )).one()
    return {"question_id": str(row.id), "version_number": row.version_number}


def pathway(e: Entry) -> str:
    """Screen 05 card each method belongs to (05-redesign-storyboard): one rule, used by both endpoints."""
    if e.kind == "measurement":
        return "remote_sensing" if e.provider else "field_measurement"
    return {"ecological_survey": "ecological", "situated": "situated", "creative": "creative"}[e.kind]


def _entry_out(e: Entry, avail: str) -> dict[str, Any]:
    return {**e.model_dump(exclude={"provider", "collection"}), "availability": avail, "pathway": pathway(e)}


def _recommend(observable_property: str | None, providers: Any, evidence: list[dict[str, Any]], spatial: int | None) -> dict[str, Any]:
    reg = load_registry()
    if observable_property is not None and observable_property not in reg.properties:
        raise HTTPException(status_code=422, detail=f"unknown observable property {observable_property!r}")
    matching = [(e, availability(e, providers)) for e in reg.entries
                if observable_property is None or observable_property in e.observable_properties]
    pick = lambda *av: [_entry_out(e, a) for e, a in matching if a in av]  # noqa: E731
    unresolved: list[str] = []
    if observable_property is None:
        unresolved.append("No observable property is chosen, so methods are not narrowed to the question.")
    elif not matching:
        unresolved.append(f"No registered method is known to inform “{reg.properties[observable_property]}”. This is unresolved, not impossible.")
    if observable_property and not pick("connected"):
        unresolved.append("No connected data source is known to inform this property; absence of a source is not absence of the phenomenon.")
    return {
        "registry": {"version": reg.version, "digest": reg.digest, "validation_status": reg.validation_status, "validation_note": reg.validation_note},
        "observable_property": observable_property,
        "properties": reg.properties,
        # What the recommendation actually used. Temporal gaps and missingness class shares are NOT inputs (not persisted / not read).
        "inputs": {"evidence_count": len(evidence), "spatial_missingness_assessments": spatial,
                   "used": ["observable_property", "registered_evidence_count", "connected_source_configuration"]
                           + (["spatial_missingness_assessment_count"] if spatial is not None else []),
                   "not_used": ["temporal_gaps", "missingness_class_shares", "question_text"]},
        "existing_evidence": evidence,
        "all_methods": [_entry_out(e, a) for e, a in matching],
        "potentially_relevant_datasets": pick("connected"),
        "complementary_methods_not_connected": pick("not_connected"),
        "needs_fieldwork": pick("needs_fieldwork"),
        "collaboration_opportunities": pick("participation"),
        "unresolved": unresolved,
    }


@router.get("/api/v1/ways-of-knowing")
async def ways_of_knowing_public(
    providers: ProvidersConfigDep, observable_property: Annotated[str | None, Query(max_length=60)] = None,
) -> dict[str, Any]:
    """Guest projection: registry + connected-source configuration only; no investigation, no private data."""
    return _recommend(observable_property, providers, [], None)


@router.get("/api/v1/investigations/{investigation_id}/ways-of-knowing")
async def ways_of_knowing(
    investigation_id: UUID, db: DbDep, actor: OptionalActorDep, providers: ProvidersConfigDep,
    observable_property: Annotated[str | None, Query(max_length=60)] = None,
) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "read")
    evidence = (await db.execute(
        text("""
            SELECT e.id, e.title, e.evidence_kind, e.epistemic_class::text AS epistemic_class
            FROM bso.investigation_evidence ie JOIN bso.evidence e ON e.id = ie.evidence_id
            WHERE ie.investigation_id = CAST(:inv AS uuid) ORDER BY e.title, e.id LIMIT 100
        """), {"inv": str(investigation_id)},
    )).fetchall()
    assessed = (await db.execute(
        text("""
            SELECT COUNT(*) FILTER (WHERE x.operation_name = 'missingness') AS spatial
            FROM bso.processing_job j JOIN bso.processing_experiment x ON x.id = j.experiment_id
            WHERE j.investigation_id = CAST(:inv AS uuid) AND j.status = 'SUCCEEDED'
        """), {"inv": str(investigation_id)},
    )).one()
    ev = [{"id": str(r.id), "title": r.title, "evidence_kind": r.evidence_kind, "epistemic_class": r.epistemic_class} for r in evidence]
    return _recommend(observable_property, providers, ev, assessed.spatial)

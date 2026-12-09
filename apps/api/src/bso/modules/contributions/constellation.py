"""the Knowledge Constellation (Knowledge Constellation) of one investigation.

Nodes are the contributions the caller may see (and the evidence versions they explicitly link). Edges are
only relationships someone stated (contribution_relation, contribution_evidence_link): none are inferred, and
an edge disappears for a viewer when either end is hidden from them (withdrawal request, restriction, draft).
Knowledge type (what it is) and review status (how it is assessed) are separate facts.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from bso import policy
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep

router = APIRouter(tags=["constellation"])
RELATIONS = ("SUPPORTS", "CHALLENGES", "CONTEXTUALIZES", "EXTENDS", "RAISES_QUESTION")
SHAREABLE = ("SUBMITTED", "UNDER_REVIEW", "ACCEPTED", "NEEDS_REVISION")


class RelationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to_contribution_id: UUID
    relation_type: str
    rationale: str = Field(min_length=1, max_length=1000)


@router.post("/api/v1/contributions/{contribution_id}/relations", status_code=201)
async def add_relation(contribution_id: UUID, body: RelationIn, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    if body.relation_type not in RELATIONS:
        raise HTTPException(status_code=422, detail=f"relation_type must be one of {list(RELATIONS)}")
    if not body.rationale.strip():
        raise HTTPException(status_code=422, detail="Say why you see this relationship")
    inv = await policy.require_contribution(db, actor, contribution_id, "own", lock=True)
    to_inv = await policy.require_contribution(db, actor, body.to_contribution_id)  # 404 if the target is not visible to you
    if to_inv != inv:
        raise HTTPException(status_code=422, detail="Both contributions must belong to the same investigation")
    if contribution_id == body.to_contribution_id:
        raise HTTPException(status_code=422, detail="A contribution cannot relate to itself")
    st = (await db.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).scalar_one()
    if st not in SHAREABLE:
        raise HTTPException(status_code=409, detail="Only a submitted contribution can be related to others; a draft is private")
    dup = (await db.execute(text("""SELECT 1 FROM bso.contribution_relation WHERE from_contribution_id = CAST(:a AS uuid)
        AND to_contribution_id = CAST(:b AS uuid) AND relation_type = :t"""), {"a": str(contribution_id), "b": str(body.to_contribution_id), "t": body.relation_type})).first()
    if dup is not None:
        raise HTTPException(status_code=409, detail="This relationship is already stated")
    r = (await db.execute(text("""INSERT INTO bso.contribution_relation (investigation_id, from_contribution_id, to_contribution_id, relation_type, rationale, created_by_actor_id)
        VALUES (CAST(:i AS uuid), CAST(:a AS uuid), CAST(:b AS uuid), :t, :r, CAST(:by AS uuid)) RETURNING id::text"""),
        {"i": str(inv), "a": str(contribution_id), "b": str(body.to_contribution_id), "t": body.relation_type, "r": body.rationale.strip(), "by": str(actor.id)})).one()
    return {"relation_id": r.id}


@router.delete("/api/v1/contribution-relations/{relation_id}", status_code=204)
async def remove_relation(relation_id: UUID, db: DbDep, actor: ActorDep) -> None:
    row = (await db.execute(text("SELECT from_contribution_id FROM bso.contribution_relation WHERE id = CAST(:r AS uuid)"), {"r": str(relation_id)})).first()
    if row is None:
        raise policy.not_found()
    await policy.require_contribution(db, actor, row.from_contribution_id, "own")  # only the person who stated it
    await db.execute(text("DELETE FROM bso.contribution_relation WHERE id = CAST(:r AS uuid)"), {"r": str(relation_id)})


def knowledge_type(content: dict[str, Any], contribution_type: str) -> str:
    return {"field_notebook": "SITUATED_KNOWLEDGE", "research_studio": "SCIENTIFIC_INTERPRETATION", "beyond_visible": "CREATIVE_INQUIRY", "living_systems": "ECOLOGICAL_INQUIRY"}.get(
        str(content.get("pathway")), "SCIENTIFIC_INTERPRETATION" if contribution_type in ("INTERPRETATION", "CHALLENGE") else "SITUATED_KNOWLEDGE" if contribution_type == "OBSERVATION" else "CREATIVE_INQUIRY" if contribution_type == "NARRATIVE" else "SCIENTIFIC_INTERPRETATION")


@router.get("/api/v1/investigations/{investigation_id}/constellation")
async def constellation(investigation_id: UUID, db: DbDep, actor: OptionalActorDep) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "read")
    p = {**policy.params(actor), "i": str(investigation_id)}
    cs = (await db.execute(text(f"""
        SELECT c.id::text AS id, c.contribution_type, c.epistemic_class::text AS epistemic_class, c.review_state::text AS review_state, c.status, c.content,
               left(COALESCE(c.content->>'title', c.content->>'account', c.content->>'survey_area', ''), 140) AS snippet,
               EXISTS (SELECT 1 FROM bso.review_message m WHERE m.contribution_id = c.id) AS in_discussion
        FROM bso.contribution c WHERE c.investigation_id = CAST(:i AS uuid) AND c.status <> 'DRAFT' AND {policy.contribution_visible("c")}
        ORDER BY c.created_at, c.id LIMIT 60"""), p)).fetchall()
    ids = {r.id for r in cs}
    nodes = [{"id": r.id, "kind": "contribution", "knowledge_type": knowledge_type(r.content, r.contribution_type), "epistemic_class": r.epistemic_class,
              "review_state": r.review_state, "status": r.status, "snippet": r.snippet, "in_discussion": r.in_discussion} for r in cs]
    rel = (await db.execute(text("""SELECT id::text AS id, from_contribution_id::text AS source, to_contribution_id::text AS target, relation_type, rationale
        FROM bso.contribution_relation WHERE investigation_id = CAST(:i AS uuid) ORDER BY created_at, id LIMIT 300"""), {"i": str(investigation_id)})).fetchall()
    edges = [{**dict(r._mapping), "explicit": True} for r in rel if r.source in ids and r.target in ids]   # both ends visible to this viewer
    ev = (await db.execute(text("""SELECT l.contribution_id::text AS source, ev.id::text AS target, e.title, l.relationship_type, COALESCE(l.rationale, '') AS rationale
        FROM bso.contribution_evidence_link l JOIN bso.evidence_version ev ON ev.id = l.evidence_version_id JOIN bso.evidence e ON e.id = ev.evidence_id
        JOIN bso.contribution c ON c.id = l.contribution_id WHERE c.investigation_id = CAST(:i AS uuid) LIMIT 300"""), {"i": str(investigation_id)})).fetchall()
    ev_edges = [r for r in ev if r.source in ids]
    for r in ev_edges:
        if not any(n["id"] == r.target for n in nodes):
            nodes.append({"id": r.target, "kind": "evidence", "knowledge_type": "REMOTE_SENSING_EVIDENCE", "snippet": r.title, "review_state": None, "status": None, "epistemic_class": None, "in_discussion": False})
    edges += [{"id": f"{r.source}:{r.target}:{r.relationship_type}", "source": r.source, "target": r.target, "relation_type": r.relationship_type, "rationale": r.rationale, "explicit": True} for r in ev_edges]
    dis = (await db.execute(text("""SELECT d.id::text AS id, d.disagreement_type::text AS disagreement_type, d.status, COALESCE(d.interpretation, '') AS interpretation
        FROM bso.disagreement d JOIN bso.comparison_assessment ca ON ca.id = d.comparison_assessment_id WHERE ca.investigation_id = CAST(:i AS uuid) ORDER BY d.created_at DESC LIMIT 10"""), {"i": str(investigation_id)})).fetchall()
    return {"nodes": nodes, "edges": edges, "disagreements": [dict(r._mapping) for r in dis], "note": "Relationships are explicitly contributed or reviewed, never inferred."}

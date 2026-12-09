"""Provenance API — trace scientific lineage from claims through evidence to source.

E12-001: GET  /api/v1/provenance/claim/{id}           — trace claim → evidence → acquisition → source
E12-002: GET  /api/v1/provenance/evidence-version/{id} — trace evidence version → processing → inputs
E12-003: POST /api/v1/provenance/derived-from          — record derived_from_link between evidence versions

Restricted nodes are identified but content is not exposed.
No lineage is fabricated: absent links return empty arrays, not invented chains.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bso import policy
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep

log = logging.getLogger(__name__)
router = APIRouter(tags=["provenance"])




# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------

class SourceNode(BaseModel):
    external_source_id: str
    provider_name: str
    catalogue_name: str
    provider_item_id: str | None


class AcquisitionNode(BaseModel):
    acquisition_id: str
    source_properties_summary: dict | None


class EvidenceVersionNode(BaseModel):
    evidence_version_id: str
    evidence_id: str
    version_number: int
    acquisition: AcquisitionNode | None
    source: SourceNode | None


class ClaimProvenanceTrace(BaseModel):
    claim_id: str
    statement: str
    epistemic_class: str
    review_state: str
    evidence_links: list[dict]           # relationship_type + evidence_version node
    derived_from: list[str]              # evidence_version_ids this evidence was derived from


class EvidenceVersionTrace(BaseModel):
    evidence_version_id: str
    evidence_id: str
    version_number: int
    acquisition: AcquisitionNode | None
    source: SourceNode | None
    processing_manifests: list[dict]     # manifest id + job id + experiment id
    derived_from: list[str]              # source evidence_version_ids


class RecordDerivedFromRequest(BaseModel):
    derived_evidence_version_id: UUID
    source_evidence_version_id: UUID
    derivation_method: str | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _fetch_acquisition_and_source(
    db: AsyncSession,
    acquisition_id: str | None,
    source_snapshot_id: str | None,
) -> tuple[AcquisitionNode | None, SourceNode | None]:
    """Fetch acquisition node from acquisition table, source node via catalogue_item_snapshot."""
    import json as _json

    acq_node = None
    if acquisition_id:
        acq_row = (await db.execute(
            text("""
                SELECT id, source_properties
                FROM bso.acquisition
                WHERE id = CAST(:acq_id AS uuid)
            """),
            {"acq_id": acquisition_id},
        )).fetchone()
        if acq_row is not None:
            sp = acq_row.source_properties
            if isinstance(sp, str):
                sp = _json.loads(sp)
            sp_summary = None
            if sp:
                sp_summary = {k: sp[k] for k in ("platform", "instrument", "datetime") if k in sp}
            acq_node = AcquisitionNode(
                acquisition_id=str(acq_row.id),
                source_properties_summary=sp_summary,
            )

    source_node = None
    if source_snapshot_id:
        snap_row = (await db.execute(
            text("""
                SELECT es.id, es.provider_name, es.catalogue_name, cis.external_item_id
                FROM bso.catalogue_item_snapshot cis
                JOIN bso.external_source es ON es.id = cis.external_source_id
                WHERE cis.id = CAST(:snap_id AS uuid)
            """),
            {"snap_id": source_snapshot_id},
        )).fetchone()
        if snap_row is not None:
            source_node = SourceNode(
                external_source_id=str(snap_row.id),
                provider_name=snap_row.provider_name,
                catalogue_name=snap_row.catalogue_name,
                provider_item_id=snap_row.external_item_id,
            )

    return acq_node, source_node


async def _fetch_derived_from(db: AsyncSession, evidence_version_id: str, actor: policy.Principal) -> list[str]:
    # Traversal shows only sources the actor may see: an id alone discloses existence.
    rows = (await db.execute(
        text(f"""
            SELECT d.source_evidence_version_id::text
            FROM bso.derived_from_link d
            JOIN bso.evidence_version v ON v.id = d.source_evidence_version_id
            WHERE d.derived_evidence_version_id = CAST(:ev_id AS uuid) AND {policy.evidence_version_visible("v")}
        """),
        {"ev_id": evidence_version_id, **policy.params(actor)},
    )).fetchall()
    return [r.source_evidence_version_id for r in rows]


# ---------------------------------------------------------------------------
# GET /api/v1/provenance/claim/{id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/provenance/claim/{claim_id}", response_model=ClaimProvenanceTrace)
async def trace_claim(claim_id: UUID, db: DbDep, actor: OptionalActorDep) -> ClaimProvenanceTrace:
    await policy.require_child(db, actor, "claim", claim_id)
    claim_row = (await db.execute(
        text("""
            SELECT id, statement, epistemic_class::text, review_state::text
            FROM bso.claim
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(claim_id)},
    )).fetchone()
    if claim_row is None:
        raise HTTPException(status_code=404, detail="Claim not found")

    # Fetch evidence links with version detail
    link_rows = (await db.execute(
        text(f"""
            SELECT cel.relationship_type, cel.rationale,
                   ev.id as ev_id, ev.evidence_id, ev.version_number,
                   ev.acquisition_id, ev.source_snapshot_id
            FROM bso.claim_evidence_link cel
            JOIN bso.evidence_version ev ON ev.id = cel.evidence_version_id
            WHERE cel.claim_id = CAST(:claim_id AS uuid) AND {policy.evidence_version_visible("ev")}
            ORDER BY cel.relationship_type, ev.id
            LIMIT 500  -- bounded response; one derived-from lookup per link follows
        """),
        {"claim_id": str(claim_id), **policy.params(actor)},
    )).fetchall()

    evidence_links: list[dict] = []
    for lr in link_rows:
        acq, src = await _fetch_acquisition_and_source(
            db,
            str(lr.acquisition_id) if lr.acquisition_id else None,
            str(lr.source_snapshot_id) if lr.source_snapshot_id else None,
        )
        derived = await _fetch_derived_from(db, str(lr.ev_id), actor)
        ev_node = EvidenceVersionNode(
            evidence_version_id=str(lr.ev_id),
            evidence_id=str(lr.evidence_id),
            version_number=lr.version_number,
            acquisition=acq,
            source=src,
        )
        evidence_links.append({
            "relationship_type": lr.relationship_type,
            "rationale": lr.rationale,
            "evidence_version": ev_node.model_dump(),
            "derived_from": derived,
        })

    return ClaimProvenanceTrace(
        claim_id=str(claim_row.id),
        statement=claim_row.statement,
        epistemic_class=claim_row.epistemic_class,
        review_state=claim_row.review_state,
        evidence_links=evidence_links,
        derived_from=[],
    )


# ---------------------------------------------------------------------------
# GET /api/v1/provenance/evidence-version/{id}
# ---------------------------------------------------------------------------

@router.get(
    "/api/v1/provenance/evidence-version/{version_id}",
    response_model=EvidenceVersionTrace,
)
async def trace_evidence_version(version_id: UUID, db: DbDep, actor: OptionalActorDep) -> EvidenceVersionTrace:
    await policy.require_evidence_version(db, actor, version_id)
    ev_row = (await db.execute(
        text("""
            SELECT id, evidence_id, version_number, acquisition_id, source_snapshot_id
            FROM bso.evidence_version
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": str(version_id)},
    )).fetchone()
    if ev_row is None:
        raise HTTPException(status_code=404, detail="Evidence version not found")

    acq, src = await _fetch_acquisition_and_source(
        db,
        str(ev_row.acquisition_id) if ev_row.acquisition_id else None,
        str(ev_row.source_snapshot_id) if ev_row.source_snapshot_id else None,
    )
    derived = await _fetch_derived_from(db, str(ev_row.id), actor)

    # Fetch processing manifests that consumed this evidence version as input
    manifest_rows = (await db.execute(
        text(f"""
            SELECT pm.id as manifest_id, pm.processing_job_id, pj.experiment_id
            FROM bso.processing_manifest pm
            JOIN bso.processing_job pj ON pj.id = pm.processing_job_id
            JOIN bso.processing_experiment px ON px.id = pj.experiment_id
            JOIN bso.investigation pi ON pi.id = px.investigation_id
            JOIN bso.processing_job_input pji
                   ON pji.processing_job_id = pj.id
                  AND pji.evidence_version_id = CAST(:ev_id AS uuid)
            WHERE {policy.investigation_visible("pi")}
            ORDER BY pm.id
        """),
        {"ev_id": str(version_id), **policy.params(actor)},
    )).fetchall()

    manifests = [
        {
            "manifest_id": str(r.manifest_id),
            "job_id": str(r.processing_job_id),
            "experiment_id": str(r.experiment_id),
        }
        for r in manifest_rows
    ]

    return EvidenceVersionTrace(
        evidence_version_id=str(ev_row.id),
        evidence_id=str(ev_row.evidence_id),
        version_number=ev_row.version_number,
        acquisition=acq,
        source=src,
        processing_manifests=manifests,
        derived_from=derived,
    )


# ---------------------------------------------------------------------------
# POST /api/v1/provenance/derived-from
# ---------------------------------------------------------------------------

@router.post("/api/v1/provenance/derived-from", status_code=201)
async def record_derived_from(body: RecordDerivedFromRequest, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    if body.derived_evidence_version_id == body.source_evidence_version_id:
        raise HTTPException(status_code=422, detail="derived and source must differ")
    await policy.require_evidence_pair_writable(db, actor, body.derived_evidence_version_id, body.source_evidence_version_id)

    for label, uid in [
        ("derived_evidence_version_id", body.derived_evidence_version_id),
        ("source_evidence_version_id", body.source_evidence_version_id),
    ]:
        row = (await db.execute(
            text("SELECT id FROM bso.evidence_version WHERE id = CAST(:id AS uuid)"),
            {"id": str(uid)},
        )).fetchone()
        if row is None:
            raise HTTPException(status_code=422, detail=f"{label} not found")

    await db.execute(
        text("""
            INSERT INTO bso.derived_from_link
                (derived_evidence_version_id, source_evidence_version_id, derivation_method)
            VALUES (CAST(:derived AS uuid), CAST(:source AS uuid), :method)
            ON CONFLICT DO NOTHING
        """),
        {
            "derived": str(body.derived_evidence_version_id),
            "source": str(body.source_evidence_version_id),
            "method": body.derivation_method,
        },
    )
    return {"status": "linked"}

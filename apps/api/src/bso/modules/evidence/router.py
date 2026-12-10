"""Evidence API — registration and retrieval endpoints.

PO-030: POST /api/v1/investigations/{id}/evidence
PO-032: GET  /api/v1/evidence-versions/{id}/sensor-passport
PO-033: GET  /api/v1/evidence/{id}
        GET  /api/v1/evidence/{id}/versions
        GET  /api/v1/evidence-versions/{id}

shortcut: no auth enforcement (D-04 open); all endpoints are open for M1.
"""

from __future__ import annotations

import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from bso import admission, policy
from bso.admission import PageDep
from bso.auth import ActorDep, OptionalActorDep
from bso.config import settings
from bso.db.session import DbDep
from bso.modules.catalogue.providers import ProvidersConfig
from bso.modules.catalogue.stac_adapter import (
    ProviderError,
    ProviderTimeoutError,
    StacCatalogueProvider,
)
from bso.modules.evidence.passport import build_passport
from bso.modules.evidence.registration import (
    InvestigationNotFound,
    register_evidence,
)

log = logging.getLogger(__name__)
router = APIRouter(tags=["evidence"])


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------

def get_providers_config() -> ProvidersConfig:
    from bso.modules.catalogue.providers import load_providers
    return load_providers(settings.providers_config_path)


ProvidersDep = Annotated[ProvidersConfig, Depends(get_providers_config)]


# ---------------------------------------------------------------------------
# Request / response DTOs
# ---------------------------------------------------------------------------

class RegisterEvidenceRequest(BaseModel):
    provider: str = Field(min_length=1, max_length=100)
    collection: str = Field(min_length=1, max_length=200)
    provider_item_id: str = Field(min_length=1, max_length=300)
    notes: str | None = Field(default=None, max_length=2000)

    model_config = {"populate_by_name": True}


class RegisterEvidenceResponse(BaseModel):
    evidence_id: str
    evidence_version_id: str
    version_number: int
    was_new_version: bool


class AssetSummary(BaseModel):
    asset_key: str
    media_type: str | None
    roles: list[str]
    canonical_href: str | None
    storage_mode: str


class EvidenceVersionDetail(BaseModel):
    id: str
    evidence_id: str
    version_number: int
    integrity_state: str
    created_at: str
    version_description: str | None
    assets: list[AssetSummary] = []


class EvidenceVersionSummary(BaseModel):
    id: str
    version_number: int
    integrity_state: str
    created_at: str


class EvidenceDetail(BaseModel):
    id: str
    title: str
    description: str | None
    evidence_kind: str
    epistemic_class: str
    review_state: str
    created_at: str
    latest_version: EvidenceVersionSummary | None


# ---------------------------------------------------------------------------
# POST /api/v1/investigations/{investigation_id}/evidence
# ---------------------------------------------------------------------------

@router.post(
    "/api/v1/investigations/{investigation_id}/evidence",
    response_model=RegisterEvidenceResponse,
    status_code=201,
    dependencies=[admission.rate_limit("registration", lambda: admission.Limit(
        settings.registration_per_minute, settings.registration_per_minute))],
)
async def register_evidence_endpoint(
    investigation_id: UUID,
    body: RegisterEvidenceRequest,
    db: DbDep,
    providers: ProvidersDep,
    actor: ActorDep,
) -> RegisterEvidenceResponse:
    # Authorize before any upstream provider call (M01-S3; admission order).
    await policy.require_investigation(db, actor, investigation_id, "write")
    try:
        provider_cfg = providers.get(body.provider)
        provider_cfg.collection(body.collection)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    adapter = StacCatalogueProvider(body.provider, provider_cfg)

    # Fetch from provider BEFORE opening the transaction (slow call outside lock)
    try:
        async with admission.upstream_slot():
            candidate = await adapter.inspect(body.collection, body.provider_item_id)
            licence = await adapter.collection_licence(body.collection)
    except ProviderTimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail={"error": "provider_timeout", "message": str(exc)},
        ) from exc
    except ProviderError as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "provider_error", "message": str(exc)},
        ) from exc

    try:
        result = await register_evidence(
            db=db,
            investigation_id=investigation_id,
            provider_id=body.provider,
            collection_key=body.collection,
            provider_item_id=body.provider_item_id,
            notes=body.notes,
            candidate=candidate,
            provider_cfg=provider_cfg,
            licence=licence,
        )
    except InvestigationNotFound as exc:
        raise HTTPException(status_code=404, detail=f"Investigation not found: {exc}") from exc

    return RegisterEvidenceResponse(
        evidence_id=str(result.evidence_id),
        evidence_version_id=str(result.evidence_version_id),
        version_number=result.version_number,
        was_new_version=result.was_new_version,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/evidence/{evidence_id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/evidence/{evidence_id}", response_model=EvidenceDetail)
async def get_evidence(evidence_id: UUID, db: DbDep, actor: OptionalActorDep) -> EvidenceDetail:
    await policy.require_evidence(db, actor, evidence_id)
    row = await db.execute(
        text(f"""
            SELECT e.id, e.title, e.description, e.evidence_kind::text,
                   e.epistemic_class::text, e.review_state::text,
                   e.created_at::text,
                   ev.id AS version_id, ev.version_number,
                   ev.integrity_state::text AS integrity_state,
                   ev.created_at::text AS version_created_at
            FROM bso.evidence e
            LEFT JOIN LATERAL (
                SELECT v.id, v.version_number, v.integrity_state, v.created_at
                FROM bso.evidence_version v
                WHERE v.evidence_id = e.id AND {policy.evidence_version_visible("v")}
                ORDER BY version_number DESC LIMIT 1
            ) ev ON TRUE
            WHERE e.id = CAST(:id AS uuid)
        """),
        {"id": str(evidence_id), **policy.params(actor)},
    )
    r = row.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Evidence not found")

    latest = None
    if r.version_id:
        latest = EvidenceVersionSummary(
            id=str(r.version_id),
            version_number=r.version_number,
            integrity_state=r.integrity_state,
            created_at=r.version_created_at,
        )

    return EvidenceDetail(
        id=str(r.id),
        title=r.title,
        description=r.description,
        evidence_kind=r.evidence_kind,
        epistemic_class=r.epistemic_class,
        review_state=r.review_state,
        created_at=r.created_at,
        latest_version=latest,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/evidence/{evidence_id}/versions
# ---------------------------------------------------------------------------

@router.get("/api/v1/evidence/{evidence_id}/versions", response_model=list[EvidenceVersionSummary])
async def list_evidence_versions(evidence_id: UUID, db: DbDep, actor: OptionalActorDep, page: PageDep) -> list[EvidenceVersionSummary]:
    await policy.require_evidence(db, actor, evidence_id)
    ev_check = await db.execute(
        text("SELECT id FROM bso.evidence WHERE id = CAST(:id AS uuid)"),
        {"id": str(evidence_id)},
    )
    if ev_check.fetchone() is None:
        raise HTTPException(status_code=404, detail="Evidence not found")

    rows = await db.execute(
        text(f"""
            SELECT v.id, v.version_number, v.integrity_state::text, v.created_at::text
            FROM bso.evidence_version v
            WHERE v.evidence_id = CAST(:ev_id AS uuid) AND {policy.evidence_version_visible("v")}
            ORDER BY v.version_number DESC, v.id
            LIMIT :page_limit OFFSET :page_offset
        """),
        {**page.params(), "ev_id": str(evidence_id), **policy.params(actor)},
    )
    return [
        EvidenceVersionSummary(
            id=str(r.id),
            version_number=r.version_number,
            integrity_state=r.integrity_state,
            created_at=r.created_at,
        )
        for r in rows.fetchall()
    ]


# ---------------------------------------------------------------------------
# GET /api/v1/evidence-versions/{version_id}
# ---------------------------------------------------------------------------

@router.get("/api/v1/evidence-versions/{version_id}", response_model=EvidenceVersionDetail)
async def get_evidence_version(version_id: UUID, db: DbDep, actor: OptionalActorDep) -> EvidenceVersionDetail:
    await policy.require_evidence_version(db, actor, version_id)
    ver = await db.execute(
        text("""
            SELECT ev.id, ev.evidence_id, ev.version_number,
                   ev.integrity_state::text, ev.created_at::text,
                   ev.version_description
            FROM bso.evidence_version ev
            WHERE ev.id = CAST(:id AS uuid)
        """),
        {"id": str(version_id)},
    )
    r = ver.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Evidence version not found")

    assets_rows = await db.execute(
        text("""
            SELECT asset_key, media_type, roles, canonical_href, storage_mode
            FROM bso.evidence_asset
            WHERE evidence_version_id = CAST(:vid AS uuid)
            ORDER BY asset_key
        """),
        {"vid": str(version_id)},
    )
    assets = [
        AssetSummary(
            asset_key=a.asset_key,
            media_type=a.media_type,
            roles=list(a.roles or []),
            canonical_href=a.canonical_href,
            storage_mode=a.storage_mode,
        )
        for a in assets_rows.fetchall()
    ]

    return EvidenceVersionDetail(
        id=str(r.id),
        evidence_id=str(r.evidence_id),
        version_number=r.version_number,
        integrity_state=r.integrity_state,
        created_at=r.created_at,
        version_description=r.version_description,
        assets=assets,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/evidence-versions/{version_id}/sensor-passport
# ---------------------------------------------------------------------------

@router.get("/api/v1/evidence-versions/{version_id}/sensor-passport")
async def get_sensor_passport(version_id: UUID, db: DbDep, actor: OptionalActorDep) -> dict[str, Any]:
    await policy.require_evidence_version(db, actor, version_id)
    row = await db.execute(
        text("""
            SELECT ev.id, ev.evidence_id, ev.version_number,
                   ev.integrity_state::text, ev.created_at::text,
                   acq.platform, acq.instrument,
                   acq.acquisition_start::text AS acquisition_start,
                   acq.source_properties,
                   snap.id AS snap_id,
                   snap.snapshot_checksum,
                   snap.retrieved_at::text AS retrieved_at,
                   snap.metadata AS item_dict,
                   ev.source_licence,
                   acq.identity_key
            FROM bso.evidence_version ev
            LEFT JOIN bso.acquisition acq ON acq.id = ev.acquisition_id
            LEFT JOIN bso.catalogue_item_snapshot snap ON snap.id = ev.source_snapshot_id
            WHERE ev.id = CAST(:id AS uuid)
        """),
        {"id": str(version_id)},
    )
    r = row.fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Evidence version not found")

    if r.item_dict is None:
        raise HTTPException(
            status_code=422,
            detail="Sensor Passport not available: no catalogue snapshot linked to this version",
        )

    item_dict: dict[str, Any] = r.item_dict

    return build_passport(
        version_id=str(r.id),
        evidence_id=str(r.evidence_id),
        version_number=r.version_number,
        platform=r.platform,
        instrument=r.instrument,
        acquisition_start=r.acquisition_start,
        footprint=None,
        source_properties=r.source_properties or {},
        snapshot_id=str(r.snap_id),
        snapshot_checksum=r.snapshot_checksum,
        retrieved_at=r.retrieved_at,
        item_dict=item_dict,
        licence=r.source_licence,
        acquisition_key=r.identity_key,
    )

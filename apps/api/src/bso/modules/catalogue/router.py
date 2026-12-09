"""Catalogue discovery API — POST /api/v1/discovery/search.

Discovery is stateless: no domain evidence is created.
Candidate identity is (provider_id, collection_id, provider_item_id).
"""

from __future__ import annotations

import logging
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator

from bso import admission
from bso.config import settings
from bso.modules.catalogue.domain import (
    AssetAvailability,
    CatalogueCandidate,
    MetadataField,
    SearchCriteria,
)
from bso.modules.catalogue.providers import ProvidersConfig
from bso.modules.catalogue.stac_adapter import (
    ProviderError,
    ProviderTimeoutError,
    StacCatalogueProvider,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/discovery", tags=["discovery"])


# ---------------------------------------------------------------------------
# Request / response DTOs
# ---------------------------------------------------------------------------

class DatetimeRange(BaseModel):
    start: str = Field(..., description="ISO 8601 start datetime (inclusive)")
    end: str = Field(..., description="ISO 8601 end datetime (inclusive)")

    @model_validator(mode="after")
    def admissible_range(self) -> DatetimeRange:
        admission.validate_dates(self.start, self.end)  # naive values read as UTC (was a 500)
        return self


class SearchFilters(BaseModel):
    maximum_scene_cloud_cover: float | None = Field(
        None, ge=0.0, le=100.0, alias="maximumSceneCloudCover"
    )

    model_config = {"populate_by_name": True}


class DiscoverySearchRequest(BaseModel):
    provider: str
    collection: str
    aoi: dict[str, Any] = Field(..., description="GeoJSON geometry")
    datetime: DatetimeRange
    filters: SearchFilters = Field(default_factory=SearchFilters)
    max_items: int = Field(20, ge=1, le=500, alias="maxItems")

    model_config = {"populate_by_name": True}

    @field_validator("aoi")
    @classmethod
    def aoi_must_be_admissible(cls, v: dict[str, Any]) -> dict[str, Any]:
        return admission.validate_aoi(v)


class MetadataFieldOut(BaseModel):
    name: str
    value: Any
    status: str
    source: str


class AssetOut(BaseModel):
    key: str
    href: str
    media_type: str | None
    roles: list[str]


class CandidateOut(BaseModel):
    provider_id: str
    collection_id: str
    provider_item_id: str
    acquired_at: str
    acquisition_key: str | None = None  # same key = same physical acquisition (T03); null = unknown
    platform: MetadataFieldOut
    instrument: MetadataFieldOut
    scene_cloud_cover: MetadataFieldOut
    intersects_aoi: MetadataFieldOut
    footprint: dict[str, Any] | None
    assets: list[AssetOut]
    asset_availability: str = AssetAvailability.NOT_CHECKED


class DiscoverySearchResponse(BaseModel):
    trace_id: str
    provider: str
    provider_endpoint: str
    collection: str
    items: list[CandidateOut]
    total_returned: int
    total_matched: int | None      # provider-reported total; null if unsupported or not comparable
    truncated: bool                # True when results were capped below total_matched
    # T02: one machine outcome per answer. Failures are HTTP errors with their own `error` code
    # (provider_not_configured, provider_disabled, collection_not_supported, provider_timeout,
    # provider_error); a 200 is complete, truncated or no_matches. No other provider is ever tried.
    outcome: str
    cloud_filter: str              # not_requested | provider | local (see SearchPage)
    # T03: products are grouped by acquisition, never merged; items of unknown identity are
    # counted apart (never assumed distinct or duplicate)
    distinct_acquisitions: int
    unknown_identity: int


# ---------------------------------------------------------------------------
# Dependency injection
# ---------------------------------------------------------------------------

def get_providers_config() -> ProvidersConfig:
    from bso.modules.catalogue.providers import load_providers

    return load_providers(settings.providers_config_path)


ProvidersConfigDep = Annotated[ProvidersConfig, Depends(get_providers_config)]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _field_out(f: MetadataField) -> MetadataFieldOut:
    return MetadataFieldOut(name=f.name, value=f.value, status=f.status, source=f.source)


def _candidate_out(c: CatalogueCandidate) -> CandidateOut:
    return CandidateOut(
        provider_id=c.provider_id,
        collection_id=c.collection_id,
        provider_item_id=c.provider_item_id,
        acquired_at=c.acquired_at,
        acquisition_key=c.acquisition_key,
        platform=_field_out(c.platform),
        instrument=_field_out(c.instrument),
        scene_cloud_cover=_field_out(c.scene_cloud_cover),
        intersects_aoi=_field_out(c.intersects_aoi),
        footprint=c.footprint,
        assets=[AssetOut(key=a.key, href=a.href, media_type=a.media_type, roles=a.roles) for a in c.assets],
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/providers")
async def list_providers(providers: ProvidersConfigDep) -> list[dict[str, object]]:
    """Return enabled provider keys and their collection keys."""
    return [
        {"id": key, "collections": list(prov.collections.keys())}
        for key, prov in providers.providers.items()
        if prov.enabled
    ]


@router.post("/search", response_model=DiscoverySearchResponse,
             dependencies=[admission.rate_limit("discovery", lambda: admission.Limit(
                 settings.discovery_per_minute, settings.discovery_per_minute))])
async def discovery_search(
    body: DiscoverySearchRequest,
    providers: ProvidersConfigDep,
) -> DiscoverySearchResponse:
    """Discover EO catalogue candidates.

    Returns candidate metadata for researcher inspection.
    No domain evidence is created.
    """
    trace_id = str(uuid.uuid4())
    log.info("discovery_search trace=%s provider=%s collection=%s", trace_id, body.provider, body.collection)

    if body.provider not in providers.providers:
        raise HTTPException(status_code=422, detail={
            "error": "provider_not_configured", "message": f"Unknown provider {body.provider!r}",
            "available": sorted(providers.providers)})
    try:
        provider_cfg = providers.get(body.provider)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"error": "provider_disabled", "message": str(exc)}) from exc

    try:
        provider_cfg.collection(body.collection)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={
            "error": "collection_not_supported", "message": str(exc)}) from exc

    adapter = StacCatalogueProvider(body.provider, provider_cfg)

    criteria = SearchCriteria(
        provider_id=body.provider,
        collection_key=body.collection,
        aoi=body.aoi,
        datetime_start=body.datetime.start,
        datetime_end=body.datetime.end,
        max_items=min(body.max_items, provider_cfg.max_items),
        cloud_cover_max=body.filters.maximum_scene_cloud_cover,
    )

    try:
        async with admission.upstream_slot():
            page = await adapter.search(criteria)
    except ProviderTimeoutError as exc:
        log.warning("discovery_search trace=%s timeout: %s", trace_id, exc)
        raise HTTPException(
            status_code=504,
            detail={"trace_id": trace_id, "error": "provider_timeout", "message": str(exc)},
        ) from exc
    except ProviderError as exc:
        log.warning("discovery_search trace=%s provider error: %s", trace_id, exc)
        raise HTTPException(
            status_code=502,
            detail={"trace_id": trace_id, "error": "provider_error", "message": str(exc)},
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return DiscoverySearchResponse(
        trace_id=trace_id,
        provider=page.provider_id,
        provider_endpoint=page.provider_endpoint,
        collection=page.stac_collection_id,
        items=[_candidate_out(c) for c in page.items],
        total_returned=len(page.items),
        total_matched=page.total_matched,
        truncated=page.truncated,
        outcome="no_matches" if not page.items and not page.truncated else "truncated" if page.truncated else "complete",
        cloud_filter=page.cloud_filter,
        distinct_acquisitions=len({i.acquisition_key for i in page.items if i.acquisition_key}),
        unknown_identity=sum(1 for i in page.items if not i.acquisition_key),
    )


# ---------------------------------------------------------------------------
# POST /api/v1/discovery/passport (Screen 03-04, D-VS-1 slice C)
# ---------------------------------------------------------------------------

class CandidatePassportRequest(BaseModel):
    provider: str
    collection: str
    item_id: str = Field(..., min_length=1, max_length=300)


@router.post("/passport",
             dependencies=[admission.rate_limit("discovery", lambda: admission.Limit(
                 settings.discovery_per_minute, settings.discovery_per_minute))])
async def candidate_passport(body: CandidatePassportRequest, providers: ProvidersConfigDep) -> dict[str, Any]:
    """Sensor Passport of a catalogue candidate, read live and stored nowhere. Same builder as a
    registered version; the registration fields are null and say why (never invented ids)."""
    from datetime import UTC, datetime

    from bso.modules.evidence.passport import build_passport

    try:
        provider_cfg = providers.get(body.provider)
        provider_cfg.collection(body.collection)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"error": "provider_or_collection_unavailable", "message": str(exc)}) from exc
    adapter = StacCatalogueProvider(body.provider, provider_cfg)
    try:
        async with admission.upstream_slot():
            cand = await adapter.inspect(body.collection, body.item_id)
            licence = await adapter.collection_licence(body.collection)
    except ProviderTimeoutError as exc:
        raise HTTPException(status_code=504, detail={"error": "provider_timeout", "message": str(exc)}) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail={"error": "provider_error", "message": str(exc)}) from exc
    now = datetime.now(UTC).isoformat()
    p = build_passport(version_id="", evidence_id="", version_number=0, platform=None, instrument=None,
                       acquisition_start=cand.acquired_at, footprint=None, source_properties={}, snapshot_id="",
                       snapshot_checksum=None, retrieved_at=now, item_dict=cand.raw_item,
                       licence=licence if licence.get("status") == "REPORTED" else None,
                       acquisition_key=cand.acquisition_key)
    if licence.get("status") != "REPORTED":
        p["licence"]["note"] = f"unknown: {licence.get('reason') or 'the provider does not state it'}"
    p.update(evidenceVersionId=None, evidenceId=None, versionNumber=None,
             provenance={"snapshotId": None, "snapshotChecksum": None, "retrievedAt": now, "registered": False,
                         "note": "Read live from the provider; not registered, nothing stored."})
    return p

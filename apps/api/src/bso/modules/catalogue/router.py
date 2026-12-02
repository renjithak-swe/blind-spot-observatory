"""Catalogue discovery API — POST /api/v1/discovery/search.

Discovery is stateless: no domain evidence is created.
Candidate identity is (provider_id, collection_id, provider_item_id).
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator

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
    def start_must_precede_end(self) -> "DatetimeRange":
        try:
            s = datetime.fromisoformat(self.start.replace("Z", "+00:00"))
            e = datetime.fromisoformat(self.end.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"datetime values must be valid ISO 8601: {exc}") from exc
        if s >= e:
            raise ValueError("datetime.start must be before datetime.end")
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
    def aoi_must_be_valid_geojson(cls, v: dict[str, Any]) -> dict[str, Any]:
        if "type" not in v:
            raise ValueError("aoi must be a valid GeoJSON geometry with a 'type' field")
        allowed = {
            "Point", "MultiPoint", "LineString", "MultiLineString",
            "Polygon", "MultiPolygon", "GeometryCollection",
        }
        if v["type"] not in allowed:
            raise ValueError(f"aoi type {v['type']!r} is not a valid GeoJSON geometry type")
        try:
            from shapely.geometry import shape as _shape
            geom = _shape(v)
            if not geom.is_valid:
                raise ValueError("aoi geometry is not a valid GeoJSON geometry (topology error)")
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"aoi is not a valid GeoJSON geometry: {exc}") from exc
        return v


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
    total_matched: int | None      # provider-reported total; null if unsupported
    truncated: bool                # True when results were capped below total_matched


# ---------------------------------------------------------------------------
# Dependency injection
# ---------------------------------------------------------------------------

def get_providers_config() -> ProvidersConfig:
    from bso.config import settings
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


@router.post("/search", response_model=DiscoverySearchResponse)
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

    try:
        provider_cfg = providers.get(body.provider)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        provider_cfg.collection(body.collection)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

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
    )

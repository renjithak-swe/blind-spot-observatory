"""Catalogue domain types — provider-agnostic candidate and search models.

The CatalogueProvider Protocol decouples the rest of the application from STAC.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol


class MetadataStatus(StrEnum):
    REPORTED = "REPORTED"
    DERIVED = "DERIVED"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_CHECKED = "NOT_CHECKED"


class AssetAvailability(StrEnum):
    AVAILABLE = "AVAILABLE"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    NOT_FOUND = "NOT_FOUND"
    SERVER_ERROR = "SERVER_ERROR"
    TIMEOUT = "TIMEOUT"
    NOT_HTTP_SCHEME = "NOT_HTTP_SCHEME"
    BLOCKED = "BLOCKED"       # rejected by SSRF guard
    NOT_CHECKED = "NOT_CHECKED"


@dataclass(frozen=True)
class MetadataField:
    name: str
    value: Any
    status: MetadataStatus
    source: str = "provider"


@dataclass(frozen=True)
class CandidateAsset:
    key: str
    href: str
    media_type: str | None
    roles: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


_BASELINE_SUFFIX = re.compile(r"_N\d{2}\.\d{2}$")


def acquisition_key(props: dict[str, Any]) -> str | None:
    """One physical acquisition across providers and reprocessings (T03): platform, grid tile and
    datatake, with the processing baseline removed from the datatake id. Earth Search reports the
    datatake as `s2:datatake_id`, CDSE as `eopf:datatake_id`; both carry `grid:code` (live trace
    2026-12-09). Any part missing gives None: unknown identity never merges two items."""
    platform, grid = props.get("platform"), props.get("grid:code")
    datatake = props.get("s2:datatake_id") or props.get("eopf:datatake_id")
    if not (isinstance(platform, str) and isinstance(grid, str) and isinstance(datatake, str)):
        return None
    return f"{platform.lower()}|{grid}|{_BASELINE_SUFFIX.sub('', datatake)}"


@dataclass(frozen=True)
class CatalogueCandidate:
    provider_id: str
    collection_id: str          # BSO collection key (e.g. "sentinel2_l2a")
    stac_collection_id: str     # provider's STAC collection id
    provider_item_id: str
    acquired_at: str            # ISO 8601
    platform: MetadataField
    instrument: MetadataField
    scene_cloud_cover: MetadataField
    intersects_aoi: MetadataField  # DERIVED or NOT_CHECKED
    footprint: dict[str, Any] | None  # GeoJSON geometry
    assets: list[CandidateAsset]
    metadata_fields: list[MetadataField]
    provider_metadata: dict[str, Any]  # original STAC item properties
    raw_item: dict[str, Any]           # full original STAC Item JSON
    acquisition_key: str | None = None  # see acquisition_key(); None = identity unknown


@dataclass(frozen=True)
class AssetAccessResult:
    provider_id: str
    collection_id: str
    provider_item_id: str
    asset_key: str
    availability: AssetAvailability
    http_status: int | None = None
    checked_at: str | None = None


@dataclass
class SearchCriteria:
    provider_id: str
    collection_key: str          # BSO key into provider collections
    aoi: dict[str, Any]          # GeoJSON geometry
    datetime_start: str          # ISO 8601
    datetime_end: str            # ISO 8601
    max_items: int = 20
    cloud_cover_max: float | None = None


@dataclass(frozen=True)
class SearchPage:
    provider_id: str
    provider_endpoint: str
    stac_collection_id: str
    items: list[CatalogueCandidate]
    total_matched: int | None    # provider-reported total; None if unsupported or not comparable
    truncated: bool              # True when items < total_matched (or matched unknown)
    # How a requested cloud-cover filter was applied (M04-S1, never silent):
    # not_requested | provider | local (provider lacks or rejected CQL2; applied here to reported values)
    cloud_filter: str = "not_requested"


class CatalogueProvider(Protocol):
    def provider_id(self) -> str: ...

    async def search(
        self, criteria: SearchCriteria, cursor: str | None = None
    ) -> SearchPage: ...

    async def inspect(self, collection_key: str, item_id: str) -> CatalogueCandidate: ...

    async def inspect_asset(
        self, collection_key: str, item_id: str, asset_key: str
    ) -> AssetAccessResult: ...

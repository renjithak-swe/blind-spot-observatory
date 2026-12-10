"""STAC adapter — wraps pystac_client behind the CatalogueProvider protocol.

pystac_client is synchronous (uses requests). All blocking calls run in
asyncio.to_thread() so they do not block the event loop.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, TypeVar
from urllib.parse import urljoin, urlparse

import pystac
import pystac_client
from pystac_client.conformance import ConformanceClasses
from pystac_client.exceptions import APIError
from pystac_client.stac_api_io import StacApiIO
from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import ReadTimeout

from bso.modules.catalogue.domain import (
    AssetAccessResult,
    AssetAvailability,
    CandidateAsset,
    CatalogueCandidate,
    MetadataField,
    MetadataStatus,
    SearchCriteria,
    SearchPage,
    acquisition_key,
)
from bso.modules.catalogue.providers import ProviderConfig

log = logging.getLogger(__name__)


T = TypeVar("T")

class _EndpointHostIO(StacApiIO):
    """Every provider request, including `next` links the provider supplies, must stay on the
    configured endpoint's host (M04-S1). pystac-client follows links with its own HTTP stack, so
    the check sits here rather than in the pinned SSRF client."""

    def __init__(self, host: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._host = host
        self.session.hooks["response"].append(self._check_redirect)  # a redirect may stay on the endpoint host, never leave it

    def _check_redirect(self, resp: Any, *_: Any, **__: Any) -> Any:
        if resp.is_redirect:
            target = urlparse(urljoin(resp.url, resp.headers.get("location", "")))
            if target.scheme != "https" or target.hostname != self._host:
                raise ProviderError(f"provider redirect left the configured endpoint host: {target.hostname!r}")
        return resp

    def request(self, href: str, method: str | None = None, headers: dict[str, str] | None = None,
                parameters: dict[str, Any] | None = None) -> str:
        parsed = urlparse(href)
        if parsed.scheme != "https" or parsed.hostname != self._host:
            raise ProviderError(f"provider link left the configured endpoint host: {parsed.hostname!r}")
        return super().request(href, method=method, headers=headers, parameters=parameters)


class ProviderError(Exception):
    """Upstream provider returned an error or unexpected response."""


class ProviderTimeoutError(ProviderError):
    """Upstream provider timed out."""


def _normalize_item(
    item_dict: dict[str, Any],
    provider_id: str,
    collection_key: str,
    stac_collection_id: str,
    aoi: dict[str, Any] | None = None,
) -> CatalogueCandidate:
    """Pure normalization: raw STAC Item dict → CatalogueCandidate.

    Missing fields become MetadataField(status=UNKNOWN), never zero or absent.
    platform and constellation are reported separately.
    """
    item = pystac.Item.from_dict(item_dict)
    props = item.properties or {}

    # platform: source-reported field, never substituted silently
    platform_val = props.get("platform")
    platform_field = MetadataField(
        name="platform",
        value=platform_val,
        status=MetadataStatus.REPORTED if platform_val is not None else MetadataStatus.UNKNOWN,
    )

    instrument_val = props.get("instruments")
    instrument_field = MetadataField(
        name="instrument",
        value=instrument_val,
        status=MetadataStatus.REPORTED if instrument_val is not None else MetadataStatus.UNKNOWN,
    )

    cloud_val = props.get("eo:cloud_cover")
    cloud_field = MetadataField(
        name="scene_cloud_cover",
        value=cloud_val,
        status=MetadataStatus.REPORTED if cloud_val is not None else MetadataStatus.UNKNOWN,
        source="provider",
    )

    if aoi is not None and item.geometry is not None:
        try:
            from shapely.geometry import shape as _shape
            intersects = _shape(item.geometry).intersects(_shape(aoi))
            intersects_field = MetadataField(
                name="intersects_aoi",
                value=intersects,
                status=MetadataStatus.DERIVED,
                source="bso",
            )
        except Exception:
            intersects_field = MetadataField(
                name="intersects_aoi", value=None, status=MetadataStatus.UNKNOWN
            )
    else:
        intersects_field = MetadataField(
            name="intersects_aoi", value=None, status=MetadataStatus.NOT_CHECKED
        )

    assets = [
        CandidateAsset(
            key=k,
            href=a.href,
            media_type=a.media_type,
            roles=list(a.roles or []),
            extra={ek: ev for ek, ev in (a.extra_fields or {}).items()},
        )
        for k, a in (item.assets or {}).items()
    ]

    acquired_at = props.get("datetime", "") or props.get("start_datetime", "") or ""

    return CatalogueCandidate(
        provider_id=provider_id,
        collection_id=collection_key,
        stac_collection_id=stac_collection_id,
        provider_item_id=item.id,
        acquired_at=acquired_at,
        platform=platform_field,
        instrument=instrument_field,
        scene_cloud_cover=cloud_field,
        intersects_aoi=intersects_field,
        footprint=item.geometry,
        assets=assets,
        metadata_fields=[platform_field, instrument_field, cloud_field, intersects_field],
        provider_metadata=props,
        raw_item=item_dict,  # preserve original dict, not pystac re-serialization
        acquisition_key=acquisition_key(props),
    )


def _item_dict_checksum(item_dict: dict[str, Any]) -> str:
    import json
    canonical = json.dumps(item_dict, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class StacCatalogueProvider:
    """CatalogueProvider backed by pystac_client.

    All network calls run in asyncio.to_thread to avoid blocking the event loop.
    """

    def __init__(self, provider_id: str, config: ProviderConfig) -> None:
        self._id = provider_id
        self._config = config

    def provider_id(self) -> str:
        return self._id

    def _io(self) -> _EndpointHostIO:
        # One retry at most (pystac-client defaults to 5 per request), per-request timeout.
        return _EndpointHostIO(urlparse(self._config.endpoint).hostname or "",
                               timeout=self._config.timeout_seconds, max_retries=1)

    def _open_client(self) -> pystac_client.Client:
        return pystac_client.Client.open(self._config.endpoint, stac_io=self._io())

    async def _call(self, fn: Callable[[], T]) -> T:
        """Run a blocking provider call under one overall deadline (M02-S3). The thread cannot be
        stopped, so if we stop waiting, admission keeps its slot until the thread really ends."""
        from bso import admission
        from bso.config import settings

        task = asyncio.ensure_future(asyncio.to_thread(fn))
        try:
            return await asyncio.wait_for(asyncio.shield(task), settings.provider_deadline_seconds)
        except TimeoutError as exc:
            admission.hold_until_done(task)
            raise ProviderTimeoutError(
                f"provider did not answer within {settings.provider_deadline_seconds:g} s") from exc
        except asyncio.CancelledError:
            admission.hold_until_done(task)
            raise

    def _wrap_error(self, exc: Exception) -> ProviderError:
        """Map pystac_client / requests exceptions to ProviderError hierarchy."""
        # ReadTimeout may be wrapped inside APIError as __context__
        ctx = exc.__context__
        if isinstance(exc, ReadTimeout) or isinstance(ctx, ReadTimeout):
            return ProviderTimeoutError(str(exc))
        if isinstance(exc, (APIError, RequestsConnectionError)):
            return ProviderError(str(exc))
        return ProviderError(str(exc))

    async def search(
        self, criteria: SearchCriteria, cursor: str | None = None
    ) -> SearchPage:
        collection_cfg = self._config.collection(criteria.collection_key)
        limit = min(criteria.max_items, self._config.max_items)
        aoi = criteria.aoi
        dt_range = f"{criteria.datetime_start}/{criteria.datetime_end}"

        def _run() -> tuple[list[dict[str, Any]], int | None, str]:
            try:
                client = self._open_client()
                kwargs: dict[str, Any] = {
                    "collections": [collection_cfg.id],
                    "intersects": aoi,
                    "datetime": dt_range,
                    "limit": min(limit, 100),  # page size; pages are followed up to max_items
                    "max_items": limit,
                }
                cloud_filter = "not_requested"
                if criteria.cloud_cover_max is not None:
                    cloud_filter = "local"
                    if client.conforms_to(ConformanceClasses.FILTER):
                        kwargs["filter"] = {
                            "op": "lte",
                            "args": [{"property": "eo:cloud_cover"}, criteria.cloud_cover_max],
                        }
                        kwargs["filter_lang"] = "cql2-json"
                        cloud_filter = "provider"
                    elif client.conforms_to(ConformanceClasses.QUERY):  # e.g. Earth Search (live, 2026-12-09)
                        kwargs["query"] = {"eo:cloud_cover": {"lte": criteria.cloud_cover_max}}
                        cloud_filter = "provider"

                def _do_search(kw: dict[str, Any]) -> tuple[list[dict[str, Any]], int | None]:
                    # The total comes from the first page (numberMatched or context.matched);
                    # ItemSearch.matched() would cost another upstream request.
                    items: list[dict[str, Any]] = []
                    total: int | None = None
                    for i, pg in enumerate(client.search(**kw).pages_as_dicts()):
                        if i == 0:
                            total = pg.get("numberMatched", (pg.get("context") or {}).get("matched"))
                        items.extend(pg.get("features", []))
                        if len(items) >= limit:
                            break
                    return items[:limit], total

                try:
                    items, total = _do_search(kwargs)
                except APIError as exc:
                    # Some providers claim CQL2 conformance but reject the filter at query time.
                    # Only that rejection is retried; timeouts and connection errors are not.
                    if cloud_filter != "provider":
                        raise
                    log.warning("Provider %s rejected the cloud filter; applying it locally: %s", self._id, exc)
                    for k in ("filter", "filter_lang", "query"):
                        kwargs.pop(k, None)
                    cloud_filter = "local"
                    items, total = _do_search(kwargs)
                return items, total, cloud_filter
            except (ReadTimeout, APIError, RequestsConnectionError) as exc:
                raise self._wrap_error(exc) from exc

        items_raw, total_matched, cloud_filter = await self._call(_run)

        raw_count = len(items_raw)
        if cloud_filter == "local":
            # The same property the provider would filter on; unreported cloud cover is kept (unknown
            # is not "clear" but also not "cloudy") and stays marked UNKNOWN on the item.
            items_raw = [it for it in items_raw
                         if (it.get("properties") or {}).get("eo:cloud_cover") is None
                         or it["properties"]["eo:cloud_cover"] <= criteria.cloud_cover_max]
            total_matched = None  # the provider's total counts unfiltered items: not comparable

        candidates = [
            _normalize_item(it, self._id, criteria.collection_key, collection_cfg.id, aoi)
            for it in items_raw
        ]

        truncated = (total_matched is None and raw_count >= limit) or (
            total_matched is not None and len(candidates) < total_matched
        )

        return SearchPage(
            provider_id=self._id,
            provider_endpoint=self._config.endpoint,
            stac_collection_id=collection_cfg.id,
            items=candidates,
            total_matched=total_matched,
            truncated=truncated,
            cloud_filter=cloud_filter,
        )

    async def inspect(self, collection_key: str, item_id: str) -> CatalogueCandidate:
        """Re-fetch a specific item from the provider. Used by registration (E03)."""
        collection_cfg = self._config.collection(collection_key)

        def _run() -> dict[str, Any] | None:
            try:
                client = self._open_client()
                search = client.search(
                    ids=[item_id],
                    collections=[collection_cfg.id],
                    max_items=1,
                )
                dicts = list(search.items_as_dicts())
                return dicts[0] if dicts else None
            except (ReadTimeout, APIError, RequestsConnectionError) as exc:
                raise self._wrap_error(exc) from exc

        item_dict = await self._call(_run)
        if item_dict is None:
            raise ProviderError(
                f"Item {item_id!r} not found in collection {collection_cfg.id!r} on {self._config.endpoint}"
            )
        return _normalize_item(item_dict, self._id, collection_key, collection_cfg.id)

    async def collection_licence(self, collection_key: str) -> dict[str, Any]:
        """The collection's declared licence, as the provider states it now (M04-S4). A failure is
        recorded as UNKNOWN with its reason; registration never invents or omits terms silently."""
        collection_cfg = self._config.collection(collection_key)

        def _run() -> dict[str, Any]:
            try:
                # One direct read: get_collection() may crawl child links when a provider does not
                # advertise the collections conformance class.
                url = f"{self._config.endpoint.rstrip('/')}/collections/{collection_cfg.id}"
                coll: dict[str, Any] = self._io().read_json(url)
                return coll
            except ValueError as exc:  # not JSON
                raise ProviderError(f"collection document unreadable: {exc}") from exc
            except (ReadTimeout, APIError, RequestsConnectionError) as exc:
                raise self._wrap_error(exc) from exc

        retrieved_at = datetime.now(UTC).isoformat()
        try:
            coll = await self._call(_run)
        except ProviderError as exc:
            return {"status": "UNKNOWN", "reason": str(exc)[:300], "collection": collection_cfg.id,
                    "retrieved_at": retrieved_at}
        link = next((lk.get("href") for lk in coll.get("links", []) if lk.get("rel") == "license"), None)
        ident = coll.get("license")
        return {"status": "REPORTED" if ident or link else "UNKNOWN", "identifier": ident, "url": link,
                "collection": collection_cfg.id, "retrieved_at": retrieved_at}

    async def inspect_asset(
        self, collection_key: str, item_id: str, asset_key: str
    ) -> AssetAccessResult:
        from bso.modules.catalogue.asset_check import check_asset_access

        candidate = await self.inspect(collection_key, item_id)
        asset = next((a for a in candidate.assets if a.key == asset_key), None)
        if asset is None:
            return AssetAccessResult(
                provider_id=self._id,
                collection_id=collection_key,
                provider_item_id=item_id,
                asset_key=asset_key,
                availability=AssetAvailability.NOT_FOUND,
                checked_at=datetime.now(tz=UTC).isoformat(),
            )

        return await check_asset_access(
            href=asset.href,
            provider_id=self._id,
            collection_id=collection_key,
            item_id=item_id,
            asset_key=asset_key,
            allowed_hosts=self._config.asset_hosts,
            timeout=self._config.timeout_seconds,
        )

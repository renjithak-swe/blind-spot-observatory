"""Asset-access verification via HEAD requests.

Follows redirects manually so each hop is SSRF-checked.
Credentials and signed URL query strings are stripped from logs.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, urlunparse

import httpx
from bso_domain.ssrf import MAX_REDIRECTS

from bso.modules.catalogue.domain import AssetAccessResult, AssetAvailability
from bso.modules.catalogue.ssrf import SsrfError, assert_safe_url, pinned_client

log = logging.getLogger(__name__)

_MAX_REDIRECTS = MAX_REDIRECTS  # one cap for every outbound fetch


def _safe_log_url(url: str) -> str:
    """Strip query string from URL before logging (may contain signed tokens)."""
    p = urlparse(url)
    return urlunparse(p._replace(query="", fragment=""))


async def check_asset_access(
    *,
    href: str,
    provider_id: str,
    collection_id: str,
    item_id: str,
    asset_key: str,
    allowed_hosts: list[str],
    timeout: int = 30,
) -> AssetAccessResult:
    """Make a HEAD request to href, following redirects with per-hop SSRF checks.

    Non-http/https hrefs (e.g. s3://) return NOT_HTTP_SCHEME without an error.
    """
    checked_at = datetime.now(tz=timezone.utc).isoformat()

    base = AssetAccessResult(
        provider_id=provider_id,
        collection_id=collection_id,
        provider_item_id=item_id,
        asset_key=asset_key,
        availability=AssetAvailability.NOT_CHECKED,
        checked_at=checked_at,
    )

    parsed = urlparse(href)
    if parsed.scheme not in ("http", "https"):
        return AssetAccessResult(**{**base.__dict__, "availability": AssetAvailability.NOT_HTTP_SCHEME})

    current_url = href
    for _hop in range(_MAX_REDIRECTS + 1):
        try:
            await asyncio.to_thread(assert_safe_url, current_url, allowed_hosts)  # DNS off the loop
        except SsrfError as exc:
            log.warning("SSRF check blocked asset fetch: %s", exc)
            return AssetAccessResult(
                **{**base.__dict__, "availability": AssetAvailability.BLOCKED}
            )

        try:
            async with pinned_client(timeout) as client:  # connect-time IP check (rebinding)
                resp = await client.head(current_url)
        except httpx.TimeoutException:
            return AssetAccessResult(
                **{**base.__dict__, "availability": AssetAvailability.TIMEOUT}
            )
        except httpx.RequestError as exc:
            log.warning("Asset HEAD request failed for %s: %s", _safe_log_url(current_url), exc)
            return AssetAccessResult(
                **{**base.__dict__, "availability": AssetAvailability.NOT_FOUND}
            )

        if resp.is_redirect:
            location = resp.headers.get("location", "")
            if not location:
                return AssetAccessResult(
                    **{**base.__dict__, "availability": AssetAvailability.NOT_FOUND}
                )
            # Resolve relative Location headers against the current URL
            current_url = urljoin(current_url, location)
            continue

        if resp.status_code in (401, 403):
            return AssetAccessResult(
                **{**base.__dict__, "availability": AssetAvailability.AUTH_REQUIRED, "http_status": resp.status_code}
            )
        if resp.status_code == 404:
            return AssetAccessResult(
                **{**base.__dict__, "availability": AssetAvailability.NOT_FOUND, "http_status": resp.status_code}
            )
        if resp.is_success:
            return AssetAccessResult(
                **{**base.__dict__, "availability": AssetAvailability.AVAILABLE, "http_status": resp.status_code}
            )

        if resp.status_code >= 500:
            log.warning("Server error %d for %s", resp.status_code, _safe_log_url(current_url))
            return AssetAccessResult(
                **{**base.__dict__, "availability": AssetAvailability.SERVER_ERROR, "http_status": resp.status_code}
            )
        log.warning("Unexpected status %d for %s", resp.status_code, _safe_log_url(current_url))
        return AssetAccessResult(
            **{**base.__dict__, "availability": AssetAvailability.NOT_FOUND, "http_status": resp.status_code}
        )

    # too many redirects
    return AssetAccessResult(
        **{**base.__dict__, "availability": AssetAvailability.NOT_FOUND}
    )

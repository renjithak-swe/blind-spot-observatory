"""Place search broker — POST /api/v1/places/search (M03-S1, ADR A04).

The browser never calls a geocoder. This route takes an explicitly submitted query, answers from
a shared cache when it can, and otherwise asks the configured geocoder (public Nominatim by
default) at most once per `geocoder_min_interval_seconds` across the whole API process, as the
Nominatim usage policy requires. Only a whitelist of fields goes back, with OSM attribution.
No user identity or email is sent upstream; the User-Agent names the application only.

A place's bounding box is for discovery. It is never an analysis area by itself.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from bso import admission
from bso.config import settings
from bso.modules.catalogue.ssrf import SsrfError, assert_safe_url, pinned_client

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/places", tags=["places"])

ATTRIBUTION = "© OpenStreetMap contributors"
USER_AGENT = "BlindSpotObservatory/0.1 (research prototype; place search broker)"
MAX_RESULTS = 6
_CACHE_MAX = 2_000

_limit = admission.peer_rate_limit(
    "places", lambda: admission.Limit(settings.places_per_minute, settings.places_per_minute))

# key -> (expires, results, the shorter query that produced them, or None for an exact answer)
_cache: dict[str, tuple[float, list[dict[str, Any]], str | None]] = {}
MAX_FALLBACKS = 2
_gate = asyncio.Lock()
_last_call = -math.inf
_waiting = 0


def reset() -> None:
    """Forget the cache and the upstream pacing (tests; never called by the app)."""
    global _last_call, _gate, _waiting
    _cache.clear()
    _last_call = -math.inf
    _gate = asyncio.Lock()
    _waiting = 0


def _client() -> httpx.AsyncClient:  # tests replace this with a MockTransport client
    return pinned_client(settings.geocoder_timeout_seconds)


def _check_url(url: str) -> None:  # tests replace this: it resolves DNS
    assert_safe_url(url, [urlparse(settings.geocoder_url).hostname or ""])


class PlaceSearchRequest(BaseModel):
    q: str = Field(..., min_length=3, max_length=200)

    @field_validator("q")
    @classmethod
    def plain_text(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3:
            raise ValueError("query must have at least 3 characters")
        if any(ord(c) < 0x20 or ord(c) == 0x7F for c in v):
            raise ValueError("query contains control characters")
        return v


class PlaceResult(BaseModel):
    display_name: str
    lat: str
    lon: str
    boundingbox: list[str]  # south, north, west, east (Nominatim order)
    osm_type: str
    osm_id: int


class PlaceSearchResponse(BaseModel):
    results: list[PlaceResult]
    attribution: str = ATTRIBUTION
    cached: bool
    # Set when the full query found nothing and these are the results for a shorter, trailing part
    # of it (the specific landmark is usually unknown to the geocoder, the locality is not).
    matched_query: str | None = None


def _fallback_queries(q: str) -> list[str]:
    """Shorter queries from the end of the words (the locality), longest first, at most MAX_FALLBACKS."""
    words = q.split()
    out: list[str] = []
    for k in range(min(len(words) - 1, 2), 0, -1):
        part = " ".join(words[-k:])
        if len(part) >= 3 and part.casefold() != q.casefold() and part not in out:
            out.append(part)
    return out[:MAX_FALLBACKS]


def _clean(raw: Any) -> list[dict[str, Any]]:
    """Keep only well-formed results and only the whitelisted fields."""
    if not isinstance(raw, list):
        raise ValueError("geocoder answered with a non-list body")
    out: list[dict[str, Any]] = []
    for r in raw[:MAX_RESULTS]:
        try:
            bbox = [str(float(x)) for x in r["boundingbox"]]
            lat, lon = float(r["lat"]), float(r["lon"])
            if len(bbox) != 4 or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            out.append({"display_name": str(r["display_name"])[:300], "lat": str(lat), "lon": str(lon),
                        "boundingbox": bbox, "osm_type": str(r["osm_type"])[:16], "osm_id": int(r["osm_id"])})
        except (KeyError, TypeError, ValueError):
            continue  # one malformed entry never fails the whole answer
    return out


async def _upstream(q: str) -> list[dict[str, Any]]:
    global _last_call, _waiting
    url = settings.geocoder_url
    await asyncio.to_thread(_check_url, url)  # DNS off the loop
    if _waiting >= settings.geocoder_max_queue:  # a short queue: beyond it, answer at once
        raise HTTPException(status_code=503, detail="Place search is busy; try again shortly.",
                            headers={"Retry-After": str(math.ceil(settings.geocoder_min_interval_seconds))})
    _waiting += 1
    try:
        async with _gate:  # one upstream call at a time, spaced for the whole process
            wait = _last_call + settings.geocoder_min_interval_seconds - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            _last_call = time.monotonic()
            async with _client() as client:
                resp = await client.get(url, params={"q": q, "format": "jsonv2", "limit": MAX_RESULTS,
                                                     "addressdetails": 0},
                                        headers={"User-Agent": USER_AGENT, "Accept-Language": "en"})
    finally:
        _waiting -= 1
    resp.raise_for_status()  # a redirect is an error too: the client never follows one
    return _clean(resp.json())


@router.post("/search", response_model=PlaceSearchResponse, dependencies=[_limit])
async def search_places(body: PlaceSearchRequest, request: Request) -> PlaceSearchResponse:
    key = body.q.casefold()
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and hit[0] > now:
        return PlaceSearchResponse(results=[PlaceResult(**r) for r in hit[1]], cached=True, matched_query=hit[2])
    matched: str | None = None
    try:
        results = await _upstream(body.q)
        for shorter in () if results else _fallback_queries(body.q):  # each call stays behind the shared pacing gate
            # every upstream call costs a token: a miss is up to three calls, so spraying queries cannot multiply the quota
            wait = admission.take_peer("places", request, admission.Limit(settings.places_per_minute, settings.places_per_minute))
            if wait:
                raise HTTPException(status_code=429, detail="Too many requests", headers={"Retry-After": str(math.ceil(wait))})
            results = await _upstream(shorter)
            if results:
                matched = shorter
                break
    except HTTPException:
        raise
    except (SsrfError, httpx.HTTPError, ValueError) as exc:
        log.warning("place search failed: %s", type(exc).__name__)  # never log the query text
        raise HTTPException(status_code=502, detail="Place search is unavailable. Try entering coordinates.") from exc
    if len(_cache) >= _CACHE_MAX:
        _cache.pop(next(iter(_cache)))
    _cache[key] = (now + settings.geocoder_cache_seconds, results, matched)
    return PlaceSearchResponse(results=[PlaceResult(**r) for r in results], cached=False, matched_query=matched)

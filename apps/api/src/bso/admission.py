"""M02-S3 admission control: reject work before it reaches the database, a provider or the queue.

One place for the rules (no duplicated business rules):
  - BodyLimit         ASGI middleware, 413 past `max_body_bytes` (counts bytes; Content-Length
                      is only a shortcut, never trusted)
  - validate_aoi      GeoJSON structure, vertex count and depth before parsing, WGS84 coordinate
                      ranges (NaN/Infinity/booleans refused), validity, geodesic area
  - validate_dates    parseable, ordered, bounded span, not in the future
  - rate_limit        in-process token buckets keyed by actor id, else the TCP peer address
  - upstream_slot     non-blocking concurrency cap on provider calls (503 + Retry-After)
  - PageDep           limit/offset for list endpoints

Single-instance limits: buckets and slots live in this process. They reset on restart, and
running N API processes multiplies every limit by N. A shared store (Redis) is not needed until
the API runs more than one process; record that decision before scaling out.
Forwarding headers (X-Forwarded-For, Forwarded) are never read; uvicorn runs with
--no-proxy-headers, so the peer address is the real TCP peer.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import math
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Query, Request
from pyproj import Geod
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from bso.auth import OptionalActorDep
from bso.config import settings

# ---------------------------------------------------------------------------
# Body size
# ---------------------------------------------------------------------------


class BodyLimit:
    """Refuse request bodies over `max_bytes` with 413, whatever Content-Length claims."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        for name, value in scope.get("headers", []):
            if name == b"content-length" and (not value.isdigit() or int(value) > self.max_bytes):
                await _send_413(send)
                return
        seen = 0

        async def counted() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.max_bytes:
                    # FastAPI re-raises HTTPException from body reading, so this becomes a 413.
                    raise HTTPException(status_code=413, detail="Request body too large")
            return message

        await self.app(scope, counted, send)


async def _send_413(send: Send) -> None:
    body = b'{"detail":"Request body too large"}'
    await send({"type": "http.response.start", "status": 413,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


# ---------------------------------------------------------------------------
# AOI geometry
# ---------------------------------------------------------------------------

# Nesting depth of `coordinates` (0 = a single position) for each GeoJSON type.
_DEPTH = {"Point": 0, "MultiPoint": 1, "LineString": 1, "MultiLineString": 2, "Polygon": 2, "MultiPolygon": 3}
_POLYGONAL = {"Polygon", "MultiPolygon"}
_GEOD = Geod(ellps="WGS84")


def _positions(node: Any, depth: int, budget: list[int]) -> None:
    """Walk raw coordinates without recursion into anything but lists; count positions."""
    if not isinstance(node, list):
        raise ValueError("coordinates must be nested arrays")
    if depth == 0:
        if len(node) not in (2, 3) or not all(isinstance(x, int | float) and not isinstance(x, bool) for x in node):
            raise ValueError("a position is 2 or 3 numbers")
        if not all(math.isfinite(x) for x in node):  # NaN/Infinity in any ordinate, z included
            raise ValueError("coordinates must be finite numbers")
        lon, lat = node[0], node[1]
        if not (-180.0 <= lon <= 180.0) or not (-90.0 <= lat <= 90.0):
            raise ValueError("coordinates must be WGS84 longitude/latitude within range")
        budget[0] -= 1
        if budget[0] < 0:
            raise ValueError(f"aoi has more than {settings.max_aoi_vertices} vertices")
        return
    for child in node:
        _positions(child, depth - 1, budget)


@dataclass(frozen=True)
class AoiFacts:
    canonical: dict[str, Any]  # the one stored and compared form (see aoi_facts)
    area_km2: float  # geodesic, WGS84
    bbox: tuple[float, float, float, float]  # west, south, east, north


def aoi_facts(geojson: Any, *, polygonal: bool = False) -> AoiFacts:
    """Validate an AOI and return its canonical form, geodesic area and bbox, else ValueError.

    Checks run cheapest first, so an oversized or malformed payload never reaches shapely.
    Canonical form (M03-S1): consecutive repeated positions removed and polygon rings in RFC 7946
    orientation (exterior counter-clockwise, holes clockwise), so a map drawing, typed
    coordinates and a bbox describing the same area store the same geometry.
    Area is geodesic on WGS84 (never square degrees). A polygon crossing the antimeridian is
    read the long way round and overestimated, which errs towards refusing.
    """
    if not isinstance(geojson, dict) or not isinstance(geojson.get("type"), str):
        raise ValueError("aoi must be a GeoJSON geometry object with a 'type'")
    if "crs" in geojson:
        raise ValueError("aoi must be RFC 7946 GeoJSON (WGS84); a 'crs' member is not accepted")
    kind = geojson["type"]
    allowed = _POLYGONAL if polygonal else _DEPTH.keys()
    if kind not in allowed:
        raise ValueError(f"aoi type must be one of {sorted(allowed)}")
    _positions(geojson.get("coordinates"), _DEPTH[kind], [settings.max_aoi_vertices])

    import shapely  # parse only after the raw structure is bounded
    from shapely.geometry import MultiPolygon, mapping, shape
    from shapely.geometry.polygon import orient

    try:
        geom = shapely.remove_repeated_points(shape(geojson))
    except (ValueError, TypeError, AttributeError, IndexError, shapely.errors.GEOSException) as exc:
        raise ValueError(f"aoi is not a valid GeoJSON geometry: {exc}") from exc
    if geom.is_empty or not geom.is_valid:
        raise ValueError("aoi geometry is empty or invalid (for example self-intersecting)")
    if geom.geom_type == "Polygon":
        geom = orient(geom, 1.0)
    elif geom.geom_type == "MultiPolygon":
        geom = MultiPolygon([orient(p, 1.0) for p in geom.geoms])
    # Per part: a signed sum would let opposite windings cancel to 0 km².
    parts = getattr(geom, "geoms", [geom])
    area_km2 = sum(abs(_GEOD.geometry_area_perimeter(p)[0]) for p in parts) / 1e6
    if not math.isfinite(area_km2) or area_km2 > settings.max_aoi_km2:
        raise ValueError(f"aoi area {area_km2:,.0f} km² exceeds the {settings.max_aoi_km2:,.0f} km² limit")
    canonical = json.loads(json.dumps(mapping(geom)))  # tuples -> lists, as GeoJSON
    w, s_, e, n = geom.bounds
    return AoiFacts(canonical, area_km2, (w, s_, e, n))


def validate_aoi(geojson: Any, *, polygonal: bool = False) -> dict[str, Any]:
    """The canonical AOI geometry if admissible, else ValueError (a 422 in models)."""
    return aoi_facts(geojson, polygonal=polygonal).canonical


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------


def parse_instant(value: str) -> datetime:
    """ISO 8601; a value without an offset is read as UTC (no naive/aware comparisons)."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError) as exc:
        raise ValueError(f"datetime values must be valid ISO 8601: {exc}") from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def validate_dates(start: str, end: str) -> None:
    s, e = parse_instant(start), parse_instant(end)
    if s >= e:
        raise ValueError("datetime.start must be before datetime.end")
    if e - s > timedelta(days=settings.max_date_span_days):
        raise ValueError(f"date range exceeds {settings.max_date_span_days} days")
    if s > datetime.now(UTC) + timedelta(days=1):
        raise ValueError("datetime.start is in the future")


# ---------------------------------------------------------------------------
# Rate limits and upstream concurrency
# ---------------------------------------------------------------------------

clock: Callable[[], float] = time.monotonic  # tests replace this; never sleep in tests


@dataclass(frozen=True)
class Limit:
    per_minute: int
    burst: int


_MAX_KEYS = 10_000  # bounded memory: a spray of new keys evicts the oldest
_buckets: dict[str, tuple[float, float]] = {}
_inflight = 0


def reset() -> None:
    """Forget all buckets and slots (tests; never called by the app)."""
    global _inflight
    _buckets.clear()
    _inflight = 0


def _take(key: str, limit: Limit) -> float:
    """Take one token; return 0 if admitted, else seconds until one is available."""
    now = clock()
    tokens, last = _buckets.pop(key, (float(limit.burst), now))
    tokens = min(float(limit.burst), tokens + (now - last) * limit.per_minute / 60.0)
    if len(_buckets) >= _MAX_KEYS:
        _buckets.pop(next(iter(_buckets)))
    if tokens >= 1.0:
        _buckets[key] = (tokens - 1.0, now)
        return 0.0
    _buckets[key] = (tokens, now)
    return (1.0 - tokens) * 60.0 / limit.per_minute


def client_key(request: Request, actor_id: Any | None) -> str:
    """Who is asking: the actor if signed in, else the TCP peer. Headers are never consulted."""
    if actor_id is not None:
        return f"actor:{actor_id}"
    peer = request.client.host if request.client else "unknown"
    try:  # one IPv6 subscriber holds a whole /64: rotating within it must not reset the bucket
        ip = ipaddress.ip_address(peer)
        if ip.version == 6 and ip.ipv4_mapped is None:
            peer = str(ipaddress.ip_network(f"{ip}/64", strict=False))
    except ValueError:
        pass
    return f"peer:{peer}"


def rate_limit(name: str, limit: Callable[[], Limit]) -> Any:
    """A dependency that spends one token from `name`'s bucket for this caller, or answers 429."""

    async def dependency(request: Request, actor: OptionalActorDep) -> None:
        wait = _take(f"{name}:{client_key(request, actor.id if actor else None)}", limit())
        if wait:
            raise HTTPException(status_code=429, detail="Too many requests",
                                headers={"Retry-After": str(math.ceil(wait))})

    return Depends(dependency)


def take_peer(name: str, request: Request, limit: Limit) -> float:
    """Spend one more token for this peer inside a handler (an expensive step after the route's own limit); seconds to wait, 0 if allowed."""
    return _take(f"{name}:{client_key(request, None)}", limit)


def peer_rate_limit(name: str, limit: Callable[[], Limit]) -> Any:
    """Like rate_limit, keyed by peer only: for routes that take no token (dev sign-in)."""

    async def dependency(request: Request) -> None:
        wait = _take(f"{name}:{client_key(request, None)}", limit())
        if wait:
            raise HTTPException(status_code=429, detail="Too many requests",
                                headers={"Retry-After": str(math.ceil(wait))})

    return Depends(dependency)


def hold_until_done(task: asyncio.Future[Any]) -> None:
    """Keep a slot for a provider thread its caller stopped waiting for (deadline, disconnect):
    a thread cannot be killed, so the slot frees only when the thread really ends."""
    global _inflight
    _inflight += 1

    def release(t: asyncio.Future[Any]) -> None:
        global _inflight
        _inflight -= 1
        if not t.cancelled():
            t.exception()  # retrieved: the caller already answered

    task.add_done_callback(release)


@asynccontextmanager
async def slot(gate: asyncio.Semaphore, wait_s: float = 20) -> AsyncIterator[None]:
    """Hold one of `gate`'s slots. A caller still waiting after `wait_s` gets 503, never an endless queue."""
    try:
        await asyncio.wait_for(gate.acquire(), wait_s)
    except TimeoutError:
        raise HTTPException(status_code=503, detail="Busy, try again shortly", headers={"Retry-After": "10"}) from None
    try:
        yield
    finally:
        gate.release()


@asynccontextmanager
async def upstream_slot() -> AsyncIterator[None]:
    """Hold one of `max_upstream_concurrency` provider-call slots, or answer 503 at once.

    Never queues: a saturated provider path sheds load instead of piling up threads."""
    global _inflight
    if _inflight >= settings.max_upstream_concurrency:
        raise HTTPException(status_code=503, detail="Provider capacity busy; retry shortly",
                            headers={"Retry-After": "5"})
    _inflight += 1  # no await between the check and the increment: atomic on one event loop
    try:
        yield
    finally:
        _inflight -= 1


# ---------------------------------------------------------------------------
# Processing budget
# ---------------------------------------------------------------------------

# A full Sentinel-2 tile (109.8 km square), rounded up: the size assumed for an input whose
# footprint is unknown. Unknown is never small (invariant 1).
FULL_SCENE_M2 = 110_000.0 ** 2
NOMINAL_GRID_M = 10.0  # budget grid only; not an effective resolution (invariant 9)


async def estimate_job_pixels(db: Any, version_ids: list[Any], aoi_id: Any | None) -> float:
    """Upper-bound pixel count for an experiment: per input, the AOI clipped to the footprint
    when both are known, else whichever is known, else a full scene. Geodesic areas (PostGIS)."""
    from sqlalchemy import text

    rows = (await db.execute(text("""
        SELECT ST_Area(a.footprint::geography) AS footprint_m2,
               (SELECT ST_Area(ST_Intersection(ST_MakeValid(a.footprint), ST_MakeValid(aoi.geometry))::geography)
                  FROM bso.area_of_interest aoi WHERE aoi.id = CAST(:aoi AS uuid)) AS clipped_m2
        FROM unnest(CAST(:ids AS uuid[])) AS v(id)
        JOIN bso.evidence_version ev ON ev.id = v.id
        LEFT JOIN bso.acquisition a ON a.id = ev.acquisition_id
    """), {"ids": [str(i) for i in version_ids], "aoi": str(aoi_id) if aoi_id else None})).fetchall()
    aoi_m2 = None
    if aoi_id:
        aoi_m2 = (await db.execute(text(
            "SELECT ST_Area(geometry::geography) FROM bso.area_of_interest WHERE id = CAST(:a AS uuid)"
        ), {"a": str(aoi_id)})).scalar_one_or_none()
    total = 0.0
    for r in rows:
        if r.footprint_m2 is not None and r.clipped_m2 is not None:
            area = r.clipped_m2
        else:
            known = [x for x in (r.footprint_m2, aoi_m2) if x is not None]
            area = min(known) if known else FULL_SCENE_M2
        total += area / NOMINAL_GRID_M ** 2
    return total + (len(version_ids) - len(rows)) * FULL_SCENE_M2 / NOMINAL_GRID_M ** 2


def require_pixel_budget(pixels: float) -> None:
    if pixels > settings.max_job_pixels:
        raise HTTPException(status_code=422, detail=(
            f"estimated {pixels:,.0f} pixels at a nominal {NOMINAL_GRID_M:g} m grid exceed the "
            f"{settings.max_job_pixels:,.0f}-pixel budget; set a smaller AOI or fewer inputs"))


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Page:
    limit: int
    offset: int

    def sql(self) -> str:
        return "LIMIT :page_limit OFFSET :page_offset"

    def params(self) -> dict[str, int]:
        return {"page_limit": self.limit, "page_offset": self.offset}


def _page(
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> Page:
    return Page(limit, offset)


PageDep = Annotated[Page, Depends(_page)]

"""A true-colour picture of one scene, cut to the area: POST /api/v1/scene-views.

Rendered by the Microsoft Planetary Computer data API (anonymous). It goes through here so the browser
never sends the area to Microsoft itself. Both sensors get the same surface-reflectance stretch
(0 to 0.3), so they can be looked at side by side. Display only: not evidence, not a measurement.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Literal

import httpx
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from shapely.geometry import shape

from bso import admission

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/scene-views", tags=["scene-views"])

API = "https://planetarycomputer.microsoft.com/api"
MAX_BYTES = 5_000_000
_limit = admission.peer_rate_limit("scene-view", lambda: admission.Limit(30, 12))

# Anything outside these shapes never reaches a URL.
LANDSAT_ID = re.compile(r"^LC0[89]_L2SP_\d{6}_\d{8}_02_T[12]$")
S2_IDS = (
    re.compile(r"^S2[ABC]_T?(?P<tile>\d{2}[A-Z]{3})_(?P<date>\d{8})(?:T\d{6})?(?:_\d+)?_L2A$"),  # Earth Search
    re.compile(r"^S2[ABC]_MSIL2A_(?P<date>\d{8})T\d{6}_N\d{4}_R\d{3}_T(?P<tile>\d{2}[A-Z]{3})_[0-9T]+(?:\.SAFE)?$"),  # Copernicus
)


class SceneViewRequest(BaseModel):
    sensor: Literal["sentinel2", "landsat"]
    item_id: str = Field(max_length=100)
    aoi: dict[str, Any]

    @field_validator("aoi")
    @classmethod
    def admissible(cls, v: dict[str, Any]) -> dict[str, Any]:
        return admission.validate_aoi(v, polygonal=True)


def render_params(collection: str, item: str, assets: tuple[str, ...], low: int, high: int) -> list[tuple[str, str]]:
    return [("collection", collection), ("item", item), *(("assets", a) for a in assets),
            ("rescale", f"{low},{high}"), ("nodata", "0"), ("max_size", "512")]


async def _sentinel_params(client: httpx.AsyncClient, item_id: str, bbox: tuple[float, ...]) -> list[tuple[str, str]] | None:
    """The same tile and day in Planetary Computer, whose item ids differ from the search provider's."""
    match = next((m for p in S2_IDS if (m := p.fullmatch(item_id))), None)
    if match is None:
        return None
    day = f"{match['date'][:4]}-{match['date'][4:6]}-{match['date'][6:]}"
    r = await client.post(f"{API}/stac/v1/search", json={
        "collections": ["sentinel-2-l2a"], "bbox": list(bbox), "datetime": f"{day}T00:00:00Z/{day}T23:59:59Z", "limit": 50})
    r.raise_for_status()
    for f in r.json().get("features", []):
        if f["id"].startswith(item_id[:3]) and f"_T{match['tile']}_" in f["id"]:
            # Baseline 04.00 added an offset of 1000 to the stored numbers.
            offset = 1000 if float(f["properties"].get("s2:processing_baseline") or 4) >= 4 else 0
            return render_params("sentinel-2-l2a", f["id"], ("B04", "B03", "B02"), offset, offset + 3000)
    return None


@router.post("", dependencies=[_limit], response_class=Response)
async def scene_view(body: SceneViewRequest) -> Response:
    bbox = shape(body.aoi).bounds
    unavailable = HTTPException(status_code=404, detail="The picture service does not have this scene.")
    try:
        async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
            if body.sensor == "landsat":
                # reflectance = DN * 0.0000275 - 0.2, so 0 to 0.3 is 7273 to 18182
                params = render_params("landsat-c2-l2", body.item_id, ("red", "green", "blue"), 7273, 18182) if LANDSAT_ID.fullmatch(body.item_id) else None
            else:
                params = await _sentinel_params(client, body.item_id, bbox)
            if params is None:
                raise unavailable
            url = f"{API}/data/v1/item/bbox/{','.join(f'{v:.6f}' for v in bbox)}.png"
            r = await client.get(url, params=params)
        if r.status_code == 404:
            raise unavailable
        r.raise_for_status()
        if r.headers.get("content-type") != "image/png" or len(r.content) > MAX_BYTES:
            raise httpx.HTTPError("unexpected response")
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        log.warning("scene view failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="The picture service is unavailable right now.") from exc
    # Names the record the picture was made from (Sentinel-2 ids differ between the two services).
    return Response(r.content, media_type="image/png", headers={"X-Source-Item": dict(params)["item"]})

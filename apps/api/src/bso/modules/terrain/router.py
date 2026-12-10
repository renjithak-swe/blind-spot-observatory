"""Terrain context for an area: POST /api/v1/terrain/summary.

Elevation from the public Copernicus DEM GLO-30 (AWS open data, no account). It is a static
reference surface, not a dated observation: it never joins the scene search or the ribbon.
The tile address is built here from whole degrees on one fixed host; nothing from the request
becomes a URL. Reads are overview-resampled so a large area stays cheap.
"""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Callable
from typing import Any

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from rasterio.errors import RasterioError
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds
from shapely.geometry import shape

from bso import admission

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/terrain", tags=["terrain"])

HOST = "https://copernicus-dem-30m.s3.amazonaws.com"
MAX_TILES = 9      # a 25,000 km² area can straddle this many 1° tiles
MAX_SIDE = 512     # samples per side per tile
GDAL_ENV = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
            "GDAL_HTTP_TIMEOUT": "20", "GDAL_HTTP_MAX_RETRY": "1"}
ATTRIBUTION = ("© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS "
               "by the European Union and ESA; all rights reserved")
LIMITS = [
    "A surface model: the heights include buildings and tree canopy, not only bare ground.",
    "Measured by radar between 2010 and 2015. It is not a current observation and cannot show change since then.",
    "Read at a reduced resolution for speed, so small peaks and pits are smoothed.",
]
_slots = asyncio.Semaphore(2)
_limit = admission.peer_rate_limit("terrain", lambda: admission.Limit(30, 10))


def tile_url(lat: int, lon: int) -> str:
    """The GLO-30 tile whose south-west corner is (lat, lon)."""
    ns, ew = ("N" if lat >= 0 else "S"), ("E" if lon >= 0 else "W")
    name = f"Copernicus_DSM_COG_10_{ns}{abs(lat):02d}_00_{ew}{abs(lon):03d}_00_DEM"
    return f"{HOST}/{name}/{name}.tif"


def summarise(geometry: dict[str, Any], address: Callable[[int, int], str] = tile_url) -> dict[str, Any]:
    """Elevation statistics inside the polygon. A tile that does not exist (open sea) is reported
    as missing, never as zero height; any other read failure raises."""
    west, south, east, north = shape(geometry).bounds
    tiles = [(la, lo) for la in range(math.floor(south), math.ceil(north)) for lo in range(math.floor(west), math.ceil(east))]
    if len(tiles) > MAX_TILES:
        raise ValueError("the area spans too many elevation tiles; choose a smaller area")
    values: list[np.ndarray] = []
    missing, spacing = 0, 0.0
    with rasterio.Env(**GDAL_ENV):
        for lat, lon in tiles:
            try:
                with rasterio.open(address(lat, lon), driver="GTiff") as src:
                    window = from_bounds(max(west, src.bounds.left), max(south, src.bounds.bottom),
                                         min(east, src.bounds.right), min(north, src.bounds.top), src.transform)
                    width, height = max(1, round(window.width)), max(1, round(window.height))
                    scale = max(1.0, width / MAX_SIDE, height / MAX_SIDE)
                    shape_out = (max(1, round(height / scale)), max(1, round(width / scale)))
                    data = src.read(1, window=window, out_shape=shape_out, masked=True)
                    transform = src.window_transform(window) @ rasterio.Affine.scale(window.width / shape_out[1], window.height / shape_out[0])
                    # all_touched: an area smaller than one sample still gets the samples it overlaps
                    inside = geometry_mask([geometry], out_shape=shape_out, transform=transform, invert=True, all_touched=True)
                    picked = data[inside]
                    values.append(np.ma.compressed(picked))
                    spacing = max(spacing, abs(transform.e) * 111_320)
            except RasterioError as exc:
                if "404" not in str(exc):
                    raise
                missing += 1
    found = np.concatenate(values) if values else np.array([])
    found = found[np.isfinite(found)]
    out: dict[str, Any] = {"tiles": len(tiles), "tiles_missing": missing, "limits": LIMITS, "attribution": ATTRIBUTION,
                           "source": "Copernicus DEM GLO-30"}
    if found.size == 0:
        return {**out, "status": "no_data", "min_m": None, "max_m": None, "mean_m": None, "relief_m": None, "sample_spacing_m": None}
    lo_m, hi_m = float(found.min()), float(found.max())
    return {**out, "status": "partial" if missing else "ok", "min_m": round(lo_m, 1), "max_m": round(hi_m, 1),
            "mean_m": round(float(found.mean()), 1), "relief_m": round(hi_m - lo_m, 1), "sample_spacing_m": round(spacing)}


class TerrainRequest(BaseModel):
    aoi: dict[str, Any]

    @field_validator("aoi")
    @classmethod
    def admissible(cls, v: dict[str, Any]) -> dict[str, Any]:
        return admission.validate_aoi(v, polygonal=True)


@router.post("/summary", dependencies=[_limit])
async def terrain_summary(body: TerrainRequest) -> dict[str, Any]:
    async with admission.slot(_slots):
        try:
            return await asyncio.to_thread(summarise, body.aoi)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (RasterioError, OSError) as exc:
            log.warning("terrain read failed: %s", type(exc).__name__)
            raise HTTPException(status_code=502, detail="Elevation data is unavailable right now. This says nothing about the place.") from exc

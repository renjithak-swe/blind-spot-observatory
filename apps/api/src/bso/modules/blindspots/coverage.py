"""What a chosen set of scenes did and did not see inside an area: POST /api/v1/coverage.

Computed on request from each scene's own quality mask, rendered onto one metre grid by Microsoft
Planetary Computer. Nothing is stored and nothing becomes evidence. Rules:
- looks from one pass (a satellite's tiles of one day) count once;
- a scene that could not be read is "not assessed", never "not observed";
- radar shows structure through cloud, not colour, so radar-only is its own class.
"""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import math
from typing import Any, Literal

import httpx
import numpy as np
import rasterio
from bso_domain import quality
from fastapi import APIRouter, HTTPException
from PIL import Image
from pydantic import BaseModel, Field, field_validator
from rasterio.errors import RasterioError
from rasterio.features import geometry_mask
from rasterio.warp import transform, transform_geom
from shapely.geometry import shape

from bso import admission
from bso.modules.blindspots import analysis
from bso.modules.sceneview import router as sceneview

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/coverage", tags=["coverage"])

POLICY = {"id": "scene-set-coverage/1", "validation": "NOT_VALIDATED", "resampling": "nearest"}
MAX_SCENES = 8
MAX_CELLS = 400  # per side
# Codes of the coverage picture; the first that applies wins.
CLASSES = [("clear", "#009E73"), ("radar_only", "#7B61B8"), ("obscured", "#56B4E9"),
           ("not_assessed", "#E69F00"), ("not_observed", "#BDBDBD")]
LOOKS = ["#D55E00", "#F0E442", "#009E73"]  # 0, 1, 2 or more clear optical looks
_slots = asyncio.Semaphore(2)
_limit = admission.peer_rate_limit("coverage", lambda: admission.Limit(12, 6))


class SceneRef(BaseModel):
    sensor: Literal["sentinel2", "landsat", "sentinel1"]
    item_id: str = Field(max_length=100)


class CoverageRequest(BaseModel):
    aoi: dict[str, Any]
    scenes: list[SceneRef] = Field(min_length=1, max_length=MAX_SCENES)

    @field_validator("aoi")
    @classmethod
    def admissible(cls, v: dict[str, Any]) -> dict[str, Any]:
        return admission.validate_aoi(v, polygonal=True)


def pass_key(sensor: str, item_id: str) -> str | None:
    """Sensor, satellite and day from the id; None when the id is not one this service reads."""
    if sensor == "landsat":
        return f"landsat|{item_id[:4]}|{item_id.split('_')[3]}" if sceneview.LANDSAT_ID.fullmatch(item_id) else None
    if sensor == "sentinel1":
        return f"sentinel1|{item_id[:3]}|{item_id.split('_')[4][:8]}" if sceneview.S1_ID.fullmatch(item_id) else None
    m = next((m for p in sceneview.S2_IDS if (m := p.fullmatch(item_id))), None)
    return f"sentinel2|{item_id[:3]}|{m['date']}" if m else None


def utm_crs(lon: float, lat: float) -> str:
    return f"EPSG:{(32600 if lat >= 0 else 32700) + min(60, int((lon + 180) // 6) + 1)}"


def looks(sensor: str, band: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(observed, clear) per pixel from one scene's mask band and footprint mask."""
    observed = mask > 0
    if sensor == "sentinel1":
        observed = observed & np.isfinite(band) & (band > 0)
        return observed, observed.copy()
    if sensor == "landsat":
        bits = band.astype(np.uint16)
        observed = observed & (bits & (1 << quality.LANDSAT_QA_FILL) == 0)
        flagged = np.logical_or.reduce([bits & (1 << b) != 0 for b in quality.LANDSAT_QA_OBSCURED.values()])
        return observed, observed & ~flagged
    unusable = quality.S2_SCL_OBSCURED + quality.S2_SCL_INVALID + quality.S2_SCL_UNKNOWN
    return observed, observed & ~np.isin(band, unusable)


def doubtful(sensor: str, band: np.ndarray, clear: np.ndarray) -> np.ndarray:
    """Pixels counted clear that the Sentinel-2 mask marks as terrain shadow or unclassified."""
    return clear & np.isin(band, quality.S2_SCL_DOUBTFUL) if sensor == "sentinel2" else np.zeros(clear.shape, bool)


def combine(inside: np.ndarray, scenes: list[dict[str, Any]]) -> dict[str, Any]:
    """Merge looks by pass, classify every pixel of the area, and count clear optical looks.
    Each scene: {sensor, pass, item_id, observed, clear} or, if unreadable, {sensor, pass, item_id, observed: None}."""
    passes: dict[str, dict[str, Any]] = {}
    failed = False
    for s in scenes:
        if s["observed"] is None:
            failed = True
            continue
        p = passes.setdefault(s["pass"], {"sensor": s["sensor"], "item_ids": [], "observed": np.zeros(inside.shape, bool),
                                          "clear": np.zeros(inside.shape, bool),
                                          "doubtful": np.zeros(inside.shape, bool), "by_record": {}})
        p["item_ids"].append(s["item_id"])
        p["observed"] |= s["observed"]
        p["clear"] |= s["clear"]
        p["by_record"][s["item_id"]] = s["clear"]
        p["doubtful"] |= s.get("doubtful", False)
    optical = [p for p in passes.values() if p["sensor"] != "sentinel1"]
    radar = [p for p in passes.values() if p["sensor"] == "sentinel1"]
    none = np.zeros(inside.shape, bool)
    clear_count = sum((p["clear"].astype(np.uint8) for p in optical), np.zeros(inside.shape, np.uint8))
    seen_optical = np.logical_or.reduce([p["observed"] for p in optical] or [none])
    seen_radar = np.logical_or.reduce([p["observed"] for p in radar] or [none])
    codes = np.full(inside.shape, 4, np.uint8)  # not observed
    if failed:
        codes[:] = 3  # unknown, not "not observed"
    codes[seen_optical] = 2
    codes[seen_radar] = 1
    codes[clear_count > 0] = 0
    total = int(inside.sum())

    def share(m: np.ndarray) -> float:
        return float((m & inside).sum()) / total

    ordered = sorted(passes.items(), key=lambda kv: kv[0].rsplit("|", 1)[1])
    return {
        "codes": codes, "clear_count": clear_count, "pass_clear": [p["by_record"] for _, p in ordered],
        "class_share": {name: share(codes == i) for i, (name, _) in enumerate(CLASSES)},
        "clear_looks_share": {"0": share(clear_count == 0), "1": share(clear_count == 1), "2+": share(clear_count >= 2)},
        "passes": [{"sensor": p["sensor"], "date": f"{(d := key.rsplit('|', 1)[1])[:4]}-{d[4:6]}-{d[6:]}",
                    "satellite": key.split("|")[1], "item_ids": p["item_ids"],
                    "clear_share": share(p["clear"]), "obscured_share": share(p["observed"] & ~p["clear"]),
                    "outside_share": share(~p["observed"]), "doubtful_share": share(p["doubtful"])}
                   for key, p in ordered],
    }


def _png(codes: np.ndarray, inside: np.ndarray, colors: list[str]) -> str:
    rgba = np.zeros((*codes.shape, 4), np.uint8)
    for i, c in enumerate(colors):
        rgba[(codes == i) & inside] = [*bytes.fromhex(c[1:]), 190]
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


async def _read(client: httpx.AsyncClient, scene: SceneRef, bbox: tuple[float, ...], size: str, crs: str) -> tuple[Any, Any, Any, str]:
    """One scene's mask band and footprint mask on the shared grid, with the record read."""
    if scene.sensor == "landsat":
        collection, item, asset = "landsat-c2-l2", scene.item_id, "qa_pixel"
    elif scene.sensor == "sentinel1":
        collection, item, asset = "sentinel-1-rtc", f"{scene.item_id}_rtc", "vv"
    else:
        params = await sceneview._sentinel_params(client, scene.item_id, bbox)
        if params is None:
            raise ValueError("no matching record")
        collection, item, asset = "sentinel-2-l2a", dict(params)["item"], "SCL"
    url = f"{sceneview.API}/data/v1/item/bbox/{','.join(f'{v:.6f}' for v in bbox)}/{size}.tif"
    r = await sceneview.get_capped(client, url, {"collection": collection, "item": item, "assets": asset,
                                                 "resampling": "nearest", "dst_crs": crs})
    r.raise_for_status()
    # Only GeoTIFF: left to choose, GDAL would also open formats that point at other files and addresses.
    with rasterio.MemoryFile(r.content) as mf, mf.open(driver="GTiff") as ds:
        return ds.read(1), ds.read(ds.count), (ds.transform, ds.shape, ds.crs), item


@router.post("", dependencies=[_limit])
async def coverage(body: CoverageRequest) -> dict[str, Any]:
    keys = [pass_key(s.sensor, s.item_id) for s in body.scenes]
    if None in keys:
        raise HTTPException(status_code=422, detail="One of the scene ids is not a Sentinel-2, Sentinel-1 or Landsat 8/9 id")
    geom = shape(body.aoi)
    bbox = geom.bounds
    crs = utm_crs(geom.centroid.x, geom.centroid.y)
    xs, ys = transform("EPSG:4326", crs, [bbox[0], bbox[2]], [bbox[1], bbox[3]])
    width_m, height_m = abs(xs[1] - xs[0]), abs(ys[1] - ys[0])
    cell = max(10.0, max(width_m, height_m) / MAX_CELLS)
    size = f"{max(1, math.ceil(width_m / cell))}x{max(1, math.ceil(height_m / cell))}"

    async with admission.slot(_slots):
        async with httpx.AsyncClient(timeout=40, follow_redirects=False) as client:
            gate = asyncio.Semaphore(4)

            async def one(s: SceneRef) -> Any:
                async with gate:
                    try:
                        return await _read(client, s, bbox, size, crs)
                    except (httpx.HTTPError, RasterioError, ValueError, KeyError) as exc:
                        log.warning("coverage read failed: %s", type(exc).__name__)
                        return None

            results = await asyncio.gather(*(one(s) for s in body.scenes))
    grids = [r[2] for r in results if r is not None]
    if not grids:
        raise HTTPException(status_code=502, detail="None of the scenes could be read right now. This says nothing about the place.")
    affine, shp, grid_crs = grids[0]
    inside = geometry_mask([transform_geom("EPSG:4326", grid_crs, body.aoi)], out_shape=shp, transform=affine, invert=True)
    if not inside.any():
        raise HTTPException(status_code=422, detail="The area is smaller than one grid cell")
    scenes = []
    for ref, key, r in zip(body.scenes, keys, results, strict=True):
        observed, clear, unsure = None, None, False
        if r is not None and r[2] == grids[0]:
            observed, clear = looks(ref.sensor, r[0], r[1])
            unsure = doubtful(ref.sensor, r[0], clear)
        scenes.append({"sensor": ref.sensor, "pass": key, "item_id": ref.item_id, "observed": observed, "clear": clear, "doubtful": unsure})
    out = combine(inside, scenes)
    not_read = [ref.item_id for ref, s in zip(body.scenes, scenes, strict=True) if s["observed"] is None]
    pair_list = analysis.pairs(out["passes"], out["pass_clear"], inside)
    h, w = shp
    corners = [affine * p for p in ((0, 0), (w, 0), (w, h), (0, h))]  # top-left, clockwise
    lons, lats = transform(grid_crs, "EPSG:4326", [c[0] for c in corners], [c[1] for c in corners])
    return {
        "policy": POLICY, "area_m2": float(inside.sum()) * abs(affine.a * affine.e), "cell_m": round(abs(affine.a), 1),
        "class_share": out["class_share"], "clear_looks_share": out["clear_looks_share"], "passes": out["passes"],
        "pairs": pair_list, "findings": analysis.findings(out, out["passes"], pair_list, len(not_read)),
        "unanswered": analysis.unanswered({s.sensor for s in body.scenes}),  # asked for, read or not
        "records": [r[3] for r in results if r is not None],
        "not_read": not_read,
        "image_corners": [[lo, la] for lo, la in zip(lons, lats, strict=True)],
        "images": {"coverage": _png(out["codes"], inside, [c for _, c in CLASSES]),
                   "clear_looks": _png(np.minimum(out["clear_count"], 2), inside, LOOKS)},
        "source": "Microsoft Planetary Computer",
    }

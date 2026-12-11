"""Operations the worker can run (M02-S5). Each runs in a child process (see runner.py).

sentinel2_ndvi 1.0.0: NDVI of one Sentinel-2 L2A scene over the experiment's AOI, from the
scene's red and NIR band COGs. Only bands served over https from an allowlisted host are fetched
(SSRF guard); others (e.g. Copernicus s3:// assets, which need credentials) fail with
INPUT_NOT_FETCHABLE. The processing baseline decides the reflectance offset; when the snapshot
does not state it, the run fails instead of guessing. Whether the result is scientifically
suitable is not assessed here (invariant 3; M05).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from bso_domain import quality

from bso_worker.errors import OperationError

_NIR_KEYS = ("nir", "B08", "B8")
_RED_KEYS = ("red", "B04", "B4")


def _band_href(assets: dict[str, str], keys: tuple[str, ...], band: str) -> str:
    for key in keys:
        if key in assets:
            href = assets[key]
            if not href.startswith("https://"):
                raise OperationError("INPUT_NOT_FETCHABLE",
                                     f"{band} band asset is not served over https", retryable=False)
            return href
    raise OperationError("INPUT_BAND_MISSING", f"no {band} band asset ({', '.join(keys)})", retryable=False)


def _lonlat_bounds(geojson: dict[str, Any]) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []

    def walk(node: Any) -> None:
        if node and isinstance(node[0], (int, float)):
            xs.append(float(node[0]))
            ys.append(float(node[1]))
        else:
            for child in node:
                walk(child)

    walk(geojson["coordinates"])
    return min(xs), min(ys), max(xs), max(ys)


def ndvi_window(nir_path: Path | str, red_path: Path | str, aoi_geojson: dict[str, Any] | None,
                baseline_ge_4: bool, out_path: Path, openers: tuple[Any, Any] = (None, None)) -> dict[str, Any]:
    """NDVI over the AOI's bounding window, written as a tiled float32 GeoTIFF (NaN = no data)."""
    import rasterio
    import rasterio.errors
    from rasterio.warp import transform_bounds
    from rasterio.windows import Window, from_bounds

    from bso_worker.ndvi import compute_ndvi

    # GTiff only: any other driver (VRT, for one) could make GDAL fetch URLs named inside the file,
    # past every SSRF check (M02-S4 review M3).
    try:
        nir_ds = rasterio.open(nir_path, driver="GTiff", opener=openers[0])
        red_ds = rasterio.open(red_path, driver="GTiff", opener=openers[1])
    except rasterio.errors.RasterioIOError as exc:
        raise OperationError("INPUT_NOT_GEOTIFF", "a band asset is not a GeoTIFF", retryable=False) from exc
    with nir_ds as nir, red_ds as red:
        if (nir.crs, nir.transform, nir.shape) != (red.crs, red.transform, red.shape):
            raise OperationError("INPUT_GRID_MISMATCH", "red and NIR bands are not on the same grid",
                                 retryable=False)
        window = Window(0, 0, nir.width, nir.height)
        if aoi_geojson is not None:
            bounds = transform_bounds("EPSG:4326", nir.crs, *_lonlat_bounds(aoi_geojson))
            window = from_bounds(*bounds, transform=nir.transform).round_offsets().round_lengths()
            window = window.intersection(Window(0, 0, nir.width, nir.height))
        nir_dn = nir.read(1, window=window)
        red_dn = red.read(1, window=window)
        ndvi = compute_ndvi(nir_dn, red_dn, baseline_ge_4=baseline_ge_4)
        profile = {
            "driver": "GTiff", "dtype": "float32", "count": 1, "nodata": float("nan"),
            "width": ndvi.shape[1], "height": ndvi.shape[0], "crs": nir.crs,
            "transform": nir.window_transform(window), "tiled": True, "blockxsize": 256,
            "blockysize": 256, "compress": "deflate",
        }
        with rasterio.open(out_path, "w", **profile) as out:
            out.write(ndvi, 1)
        return {"crs": str(nir.crs), "shape": [int(ndvi.shape[0]), int(ndvi.shape[1])]}


def _read_guarded(spec: dict[str, Any], hrefs: list[str], work: Any,
                  query: str | None = None) -> tuple[Any, list[dict[str, Any]]]:
    """Run `work(openers)` with one guarded range reader per href (M04-S3) and return its result
    plus what was actually read (invariant 5). Reader failures, which GDAL wraps, are reported
    under their own codes."""
    from bso_worker.assets import DownloadError, DownloadRetryableError
    from bso_worker.rangefile import ObjectChanged, RangeReader, opener_for

    pinned: dict[str, str] = spec.get("pinned_etags") or {}

    def failed(exc: DownloadError | DownloadRetryableError) -> OperationError:
        if isinstance(exc, ObjectChanged) and pinned:
            return OperationError("ORIGINAL_INPUT_UNAVAILABLE",
                                  f"the recorded version of an input is no longer served: {exc}", retryable=False)
        if isinstance(exc, DownloadRetryableError):
            return OperationError("INPUT_DOWNLOAD_RETRYABLE", str(exc), retryable=True)
        return OperationError("INPUT_DOWNLOAD_FAILED", str(exc), retryable=False)

    readers: list[RangeReader] = []
    signature: dict[str, Any] = {"query": query} if query else {}
    try:
        try:
            for href in hrefs:
                readers.append(RangeReader(href, spec["allowed_hosts"], max_bytes=spec["max_download_bytes"],
                                           expected_etag=pinned.get(href), **signature))
        except (DownloadError, DownloadRetryableError) as exc:
            raise failed(exc) from exc
        try:
            result = work([opener_for(r, h) for r, h in zip(readers, hrefs, strict=True)])
        except Exception as exc:
            cause = next((r.failure for r in readers if r.failure is not None), None)
            if cause is not None:
                raise failed(cause) from exc
            raise
        return result, [{"href": h, **r.identity()} for r, h in zip(readers, hrefs, strict=True)]
    finally:
        for r in readers:
            r.dispose()


def _one_scene(spec: dict[str, Any], op: str) -> dict[str, Any]:
    if len(spec["inputs"]) != 1:
        raise OperationError("INPUT_COUNT_UNSUPPORTED", f"{op} takes one scene; got {len(spec['inputs'])}",
                             retryable=False)
    scene: dict[str, Any] = spec["inputs"][0]
    return scene


def _software() -> dict[str, str]:
    import rasterio
    return {"gdal": rasterio.__gdal_version__, "rasterio": rasterio.__version__}


def sentinel2_ndvi(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    scene = _one_scene(spec, "sentinel2_ndvi 1.0.0")
    baseline = scene.get("processing_baseline")
    if baseline is None:
        raise OperationError("METADATA_MISSING", "processing baseline not in the catalogue snapshot",
                             retryable=False)
    nir_href = _band_href(scene["assets"], _NIR_KEYS, "NIR")
    red_href = _band_href(scene["assets"], _RED_KEYS, "red")
    out = workdir / "output.tif"
    baseline_ge_4 = float(baseline) >= 4.0
    info, read = _read_guarded(spec, [nir_href, red_href], lambda op: ndvi_window(
        nir_href, red_href, spec.get("aoi"), baseline_ge_4, out, openers=(op[0], op[1])))
    for item, band in zip(read, ("nir", "red"), strict=True):
        item.update({"band": band, "version_id": scene["version_id"], "processing_baseline": str(baseline),
                     "reflectance_offset": "-1000" if baseline_ge_4 else "0"})
    return {"path": out.name, **info, "input_details": read, "software": _software()}


_VISUAL_KEYS = ("visual", "TCI", "TCI_10m")


def source_preview(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    """source_preview 1.0.0: the provider's own true-colour rendering (the `visual` / TCI asset),
    clipped to the AOI window and copied unchanged: no stretch, no colour choice of ours. It shows
    what the source looked like; it is not an analysis product and carries no measurement."""
    import rasterio
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds

    scene = _one_scene(spec, "source_preview 1.0.0")
    aoi = spec.get("aoi")
    if aoi is None:
        raise OperationError("AOI_REQUIRED", "a source preview is clipped to the area; none was given",
                             retryable=False)
    href = _band_href(scene["assets"], _VISUAL_KEYS, "true-colour (visual)")
    out = workdir / "output.tif"

    def clip(openers: list[Any]) -> dict[str, Any]:
        try:
            src_ds = rasterio.open(href, driver="GTiff", opener=openers[0])
        except rasterio.errors.RasterioIOError as exc:
            raise OperationError("INPUT_NOT_GEOTIFF", "the visual asset is not a GeoTIFF", retryable=False) from exc
        with src_ds as src:
            if src.count != 3 or src.dtypes[0] != "uint8":
                raise OperationError("INPUT_NOT_RGB", f"visual asset is {src.count} x {src.dtypes[0]}, "
                                     "not 3-band 8-bit", retryable=False)
            bounds = transform_bounds("EPSG:4326", src.crs, *_lonlat_bounds(aoi))
            window = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
            window = window.intersection(rasterio.windows.Window(0, 0, src.width, src.height))
            rgb = src.read(window=window)
            profile = {"driver": "GTiff", "dtype": "uint8", "count": 3, "nodata": src.nodata,
                       "width": rgb.shape[2], "height": rgb.shape[1], "crs": src.crs,
                       "transform": src.window_transform(window), "tiled": True, "blockxsize": 256,
                       "blockysize": 256, "compress": "deflate", "photometric": "RGB"}
            with rasterio.open(out, "w", **profile) as dst:
                dst.write(rgb)
            return {"crs": str(src.crs), "shape": [int(rgb.shape[1]), int(rgb.shape[2])]}

    info, read = _read_guarded(spec, [href], clip)
    read[0].update({"band": "visual", "version_id": scene["version_id"]})
    return {"path": out.name, **info, "input_details": read, "software": _software(),
            "kind": "source_preview"}


_SCL_KEYS = ("scl", "SCL", "SCL_20m")


def _ring_area(ring: list[list[float]]) -> float:
    x = [p[0] for p in ring]
    y = [p[1] for p in ring]
    return 0.5 * abs(sum(x[i] * y[i + 1] - x[i + 1] * y[i] for i in range(len(ring) - 1)))


def polygon_area(geom: dict[str, Any]) -> float:
    """Area of a (Multi)Polygon in its own planar units: exterior rings minus holes."""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return sum(_ring_area(p[0]) - sum(_ring_area(h) for h in p[1:]) for p in polys)


def ndvi_masked(paths: tuple[str, str, str], openers: list[Any], aoi: dict[str, Any], cals: tuple[Any, Any],
                profile: dict[str, Any], out_path: Path) -> dict[str, Any]:
    """NDVI over the AOI polygon on the 10 m grid, with the SCL mask resampled by nearest neighbour,
    written as float32 (NaN = excluded), plus area statistics."""
    import rasterio
    import rasterio.errors
    from rasterio.enums import Resampling
    from rasterio.features import geometry_mask
    from rasterio.warp import transform_geom
    from rasterio.windows import Window, from_bounds

    from bso_worker.ndvi_method import ndvi_with_masks, statistics

    try:
        nir_ds, red_ds, scl_ds = [rasterio.open(p, driver="GTiff", opener=o) for p, o in zip(paths, openers, strict=True)]
    except rasterio.errors.RasterioIOError as exc:
        raise OperationError("INPUT_NOT_GEOTIFF", "a band asset is not a GeoTIFF", retryable=False) from exc
    with nir_ds as nir, red_ds as red, scl_ds as scl:
        if (nir.crs, nir.transform, nir.shape) != (red.crs, red.transform, red.shape) or scl.crs != nir.crs:
            raise OperationError("INPUT_GRID_MISMATCH", "red, NIR and SCL are not on one grid", retryable=False)
        if not nir.crs.is_projected or nir.crs.linear_units not in ("metre", "meter"):
            raise OperationError("INPUT_GRID_UNSUPPORTED", f"{nir.crs} is not a metric projected grid", retryable=False)
        geom = transform_geom("EPSG:4326", nir.crs, aoi)
        xs, ys = zip(*(pt for poly in (geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]])
                       for ring in poly for pt in ring), strict=True)
        window = from_bounds(min(xs), min(ys), max(xs), max(ys), transform=nir.transform)
        window = window.round_offsets().round_lengths().intersection(Window(0, 0, nir.width, nir.height))
        transform = nir.window_transform(window)
        shape = (int(window.height), int(window.width))
        inside = geometry_mask([geom], out_shape=shape, transform=transform, invert=True)  # pixel centre rule
        nir_dn, red_dn = nir.read(1, window=window), red.read(1, window=window)
        # The same ground window on the 20 m grid, read onto the 10 m pixels: categorical, so nearest.
        scl_window = from_bounds(*rasterio.windows.bounds(window, nir.transform), transform=scl.transform)
        scl_arr = scl.read(1, window=scl_window, out_shape=shape, resampling=Resampling.nearest)
        ndvi, masks = ndvi_with_masks(nir_dn, red_dn, cals[0], cals[1], inside, scl_arr, profile)
        stats = statistics(ndvi, masks, inside, scl_arr, pixel_area_m2=abs(transform.a * transform.e),
                           aoi_area_m2=polygon_area(geom))
        out_profile = {"driver": "GTiff", "dtype": "float32", "count": 1, "nodata": float("nan"),
                       "width": shape[1], "height": shape[0], "crs": nir.crs, "transform": transform,
                       "tiled": True, "blockxsize": 256, "blockysize": 256, "compress": "deflate"}
        with rasterio.open(out_path, "w", **out_profile) as out:
            out.write(ndvi, 1)
        return {"crs": str(nir.crs), "shape": list(shape), "grid": list(transform)[:6], "statistics": stats}


def sentinel2_ndvi_v2(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    """sentinel2_ndvi 2.0.0 (M05): see ndvi_method for calibration, masks and statistics."""
    from bso_worker.ndvi_method import METHOD_PROFILES, calibration

    scene = _one_scene(spec, "sentinel2_ndvi 2.0.0")
    if spec.get("aoi") is None:
        raise OperationError("AOI_REQUIRED", "NDVI statistics are computed over an area; set one", retryable=False)
    policy = spec["parameters"].get("cloud_mask_policy", "strict")
    profile = METHOD_PROFILES.get(policy)
    if profile is None:
        raise OperationError("PARAMETER_UNSUPPORTED", f"cloud_mask_policy {policy!r}", retryable=False)
    keys = [next((k for k in ks if k in scene["assets"]), ks[0]) for ks in (_NIR_KEYS, _RED_KEYS, _SCL_KEYS)]
    hrefs = [_band_href(scene["assets"], ks, band)
             for ks, band in ((_NIR_KEYS, "NIR"), (_RED_KEYS, "red"), (_SCL_KEYS, "SCL"))]
    declared = scene.get("representation") or {}
    baseline = scene.get("processing_baseline")
    cals = (calibration(declared.get(keys[0]), baseline, "NIR"), calibration(declared.get(keys[1]), baseline, "red"))
    out = workdir / "output.tif"
    info, read = _read_guarded(spec, hrefs, lambda op: ndvi_masked(
        (hrefs[0], hrefs[1], hrefs[2]), op, spec["aoi"], cals, profile, out))
    for item, band, cal in zip(read, ("nir", "red", "scl"), (*cals, None), strict=True):
        item.update({"band": band, "asset_key": keys[("nir", "red", "scl").index(band)],
                     "version_id": scene["version_id"], "processing_baseline": baseline,
                     "calibration": cal.as_dict() if cal else {"categorical": True, "resampling": "nearest"}})
    return {"path": out.name, "crs": info["crs"], "shape": info["shape"], "input_details": read,
            "software": _software(),
            "method": {"profile": profile, "grid": {"crs": info["crs"], "transform": info["grid"]},
                       "statistics": info["statistics"]}}


def missingness_raster(paths: tuple[str, str, str], openers: list[Any], aoi: dict[str, Any],
                       footprint: dict[str, Any], cals: tuple[Any, Any], policy: dict[str, Any],
                       out_path: Path) -> dict[str, Any]:
    """Six-class missingness over the AOI's full bounding box on the bands' 10 m grid. Pixels beyond
    the raster are read as nodata (they are then outside the footprint, which lies within the tile)."""
    import math as m

    import numpy as np
    import rasterio
    import rasterio.errors
    from affine import Affine
    from rasterio.enums import Resampling
    from rasterio.features import geometry_mask
    from rasterio.warp import transform_geom
    from rasterio.windows import Window, from_bounds

    from bso_worker.missingness import SCL_UNAVAILABLE, assess, classify, coverage_fraction

    try:
        nir_ds, red_ds, scl_ds = [rasterio.open(p, driver="GTiff", opener=o) for p, o in zip(paths, openers, strict=True)]
    except rasterio.errors.RasterioIOError as exc:
        raise OperationError("INPUT_NOT_GEOTIFF", "a band asset is not a GeoTIFF", retryable=False) from exc
    with nir_ds as nir, red_ds as red, scl_ds as scl:
        if (nir.crs, nir.transform, nir.shape) != (red.crs, red.transform, red.shape) or scl.crs != nir.crs:
            raise OperationError("INPUT_GRID_MISMATCH", "red, NIR and SCL are not on one grid", retryable=False)
        if not nir.crs.is_projected or nir.crs.linear_units not in ("metre", "meter"):
            raise OperationError("INPUT_GRID_UNSUPPORTED", f"{nir.crs} is not a metric projected grid", retryable=False)
        geom = transform_geom("EPSG:4326", nir.crs, aoi)
        fp = transform_geom("EPSG:4326", nir.crs, footprint)
        xs, ys = zip(*(pt for poly in (geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]])
                       for ring in poly for pt in ring), strict=True)
        w = from_bounds(min(xs), min(ys), max(xs), max(ys), transform=nir.transform)
        col0, row0 = m.floor(w.col_off), m.floor(w.row_off)  # outward, so no AOI edge is cut
        window = Window(col0, row0, m.ceil(w.col_off + w.width) - col0, m.ceil(w.row_off + w.height) - row0)
        shape = (int(window.height), int(window.width))
        transform = nir.window_transform(window)
        k = policy["subsample"]
        fine = transform @ Affine.scale(1 / k)
        fine_shape = (shape[0] * k, shape[1] * k)
        in_aoi = geometry_mask([geom], out_shape=fine_shape, transform=fine, invert=True)
        in_fp = geometry_mask([fp], out_shape=fine_shape, transform=fine, invert=True)
        aoi_frac, aoi_fp_frac = coverage_fraction(in_aoi, k), coverage_fraction(in_aoi & in_fp, k)
        # Read the part of the window that lies on the raster; the rest stays nodata / unavailable.
        nir_dn = np.full(shape, cals[0].nodata, dtype=np.float64)
        red_dn = np.full(shape, cals[1].nodata, dtype=np.float64)
        scl_arr = np.full(shape, SCL_UNAVAILABLE, dtype=np.uint8)
        on = window.intersection(Window(0, 0, nir.width, nir.height)) if (
            col0 < nir.width and row0 < nir.height and col0 + shape[1] > 0 and row0 + shape[0] > 0) else None
        if on is not None:
            r0, c0 = int(on.row_off) - row0, int(on.col_off) - col0
            sl = (slice(r0, r0 + int(on.height)), slice(c0, c0 + int(on.width)))
            nir_dn[sl], red_dn[sl] = nir.read(1, window=on), red.read(1, window=on)
            # Categorical 20 m classes onto the 10 m pixels: nearest neighbour.
            scl_win = from_bounds(*rasterio.windows.bounds(on, nir.transform), transform=scl.transform)
            scl_arr[sl] = scl.read(1, window=scl_win, out_shape=(int(on.height), int(on.width)),
                                   resampling=Resampling.nearest)
        cls = classify(nir_dn, red_dn, scl_arr, cals[0], cals[1], policy)
        try:
            record, display = assess(aoi_frac, aoi_fp_frac, cls, abs(transform.a * transform.e),
                                     polygon_area(geom), policy)
        except ValueError as exc:
            raise OperationError("AREA_CLOSURE_FAILED", str(exc), retryable=False) from exc
        with rasterio.open(out_path, "w", driver="GTiff", dtype="uint8", count=1, nodata=0, width=shape[1],
                           height=shape[0], crs=nir.crs, transform=transform, tiled=True, blockxsize=256,
                           blockysize=256, compress="deflate") as out:
            out.write(display, 1)
        return {"crs": str(nir.crs), "shape": list(shape), "grid": list(transform)[:6], "assessment": record}


def missingness(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    """missingness 1.0.0 (M06): where one scene is usable for the NDVI method inside the AOI, and why
    not elsewhere. An assessment, not evidence (manifest.NON_EVIDENCE_OPERATIONS)."""
    from bso_worker.missingness import CLASSES, POLICIES
    from bso_worker.ndvi_method import calibration

    scene = _one_scene(spec, "missingness 1.0.0")
    if spec.get("aoi") is None:
        raise OperationError("AOI_REQUIRED", "missingness is assessed over an area; set one", retryable=False)
    if not scene.get("footprint"):
        raise OperationError("FOOTPRINT_MISSING", "the acquisition has no recorded footprint, so 'outside the "
                             "footprint' cannot be told from 'no data'", retryable=False)
    policy = POLICIES.get(spec["parameters"].get("policy", "s2-l2a-missingness/1"))
    if policy is None:
        raise OperationError("PARAMETER_UNSUPPORTED", f"policy {spec['parameters'].get('policy')!r}", retryable=False)
    keys = [next((k for k in ks if k in scene["assets"]), ks[0]) for ks in (_NIR_KEYS, _RED_KEYS, _SCL_KEYS)]
    hrefs = [_band_href(scene["assets"], ks, band)
             for ks, band in ((_NIR_KEYS, "NIR"), (_RED_KEYS, "red"), (_SCL_KEYS, "SCL"))]
    declared = scene.get("representation") or {}
    baseline = scene.get("processing_baseline")
    cals = (calibration(declared.get(keys[0]), baseline, "NIR"), calibration(declared.get(keys[1]), baseline, "red"))
    out = workdir / "output.tif"
    info, read = _read_guarded(spec, hrefs, lambda op: missingness_raster(
        (hrefs[0], hrefs[1], hrefs[2]), op, spec["aoi"], scene["footprint"], cals, policy, out))
    for item, band, cal in zip(read, ("nir", "red", "scl"), (*cals, None), strict=True):
        item.update({"band": band, "asset_key": keys[("nir", "red", "scl").index(band)],
                     "version_id": scene["version_id"], "processing_baseline": baseline,
                     "calibration": cal.as_dict() if cal else {"categorical": True, "resampling": "nearest"}})
    return {"path": out.name, "crs": info["crs"], "shape": info["shape"], "input_details": read,
            "software": _software(),
            "method": {"policy": policy, "classes": CLASSES, "grid": {"crs": info["crs"], "transform": info["grid"]},
                       "scope": {"evidence_version_id": scene["version_id"], "acquired_at": scene.get("acquired_at"),
                                 "footprint": "acquisition footprint as recorded from the catalogue"},
                       "assessment": info["assessment"]}}


def ndvi_difference(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    """ndvi_difference 1.0.0 (M05): later minus earlier (input order 1 minus 0) of two NDVI 2.0.0
    products the API found compatible. Both must be on one grid; nothing is resampled. Only
    pixels valid in both count (common validity mask); a pixel missing in either is NaN, never 0."""
    import numpy as np
    import rasterio
    from rasterio.features import geometry_mask
    from rasterio.warp import transform_geom

    from bso_worker.ndvi_method import difference_statistics

    if len(spec["inputs"]) != 2 or not all(i.get("staged") for i in spec["inputs"]):
        raise OperationError("INPUT_COUNT_UNSUPPORTED", "ndvi_difference takes two staged products", retryable=False)
    earlier, later = sorted(spec["inputs"], key=lambda i: i["order"])
    t0, t1 = earlier.get("source_acquired_at"), later.get("source_acquired_at")
    if t0 is not None and t1 is not None and not t0 < t1:  # the API orders by time; never trust a swap
        raise OperationError("INPUT_ORDER_INVALID", f"'earlier' was acquired {t0}, not before 'later' {t1}",
                             retryable=False)
    with rasterio.open(workdir / earlier["staged"], driver="GTiff") as a, \
         rasterio.open(workdir / later["staged"], driver="GTiff") as b:
        if (a.crs, a.transform, a.shape) != (b.crs, b.transform, b.shape):
            raise OperationError("INPUT_GRID_MISMATCH", "the two products are not on one grid", retryable=False)
        if spec.get("aoi") is None:
            raise OperationError("AOI_REQUIRED", "the difference is computed over the products' area", retryable=False)
        inside = geometry_mask([transform_geom("EPSG:4326", a.crs, spec["aoi"])], out_shape=a.shape,
                               transform=a.transform, invert=True)
        diff, stats = difference_statistics(a.read(1), b.read(1), inside, pixel_area_m2=abs(a.transform.a * a.transform.e))
        profile = {"driver": "GTiff", "dtype": "float32", "count": 1, "nodata": float("nan"),
                   "width": a.width, "height": a.height, "crs": a.crs, "transform": a.transform,
                   "tiled": True, "blockxsize": 256, "blockysize": 256, "compress": "deflate"}
        out = workdir / "output.tif"
        with rasterio.open(out, "w", **profile) as dst:
            dst.write(diff.astype(np.float32), 1)
        return {"path": out.name, "crs": str(a.crs), "shape": [a.height, a.width], "software": _software(),
                "input_details": [{"version_id": i["version_id"], "role": "earlier" if i is earlier else "later",
                                   "source_acquired_at": i.get("source_acquired_at"),
                                   "sha256": i["product"]["sha256"], "s3_uri": i["product"]["s3_uri"]}
                                  for i in (earlier, later)],
                "method": {"profile": {"id": "ndvi-difference/1", "definition": "later − earlier, common valid pixels",
                                       "validation": "NOT_VALIDATED"},
                           "grid": {"crs": str(a.crs), "transform": list(a.transform)[:6]}, "statistics": stats}}


# --- Landsat 8/9 NDVI -------------------------------------------------------------------------------
# The registered assets are in a requester-pays bucket. The pixels are read from Microsoft Planetary
# Computer's copy of the same scene id, and the manifest says so.
_PC = "https://planetarycomputer.microsoft.com/api"
_LANDSAT_ID = re.compile(r"LC0[89]_L2SP_\d{6}_\d{8}_02_T[12]")
_LANDSAT_BANDS = (("nir", "nir08"), ("red", "red"), ("qa", "qa_pixel"))
# QA_PIXEL bits (the bit table the item declares): any of these excludes the pixel.
_QA_BITS = {"fill": quality.LANDSAT_QA_FILL, **quality.LANDSAT_QA_OBSCURED}
LANDSAT_PROFILE = {"id": "landsat-c2-l2-ndvi-qa-strict/1", "qa_invalid_bits": _QA_BITS,
                   "negative_reflectance": "invalid", "aoi_pixel_rule": "pixel centre inside the AOI polygon",
                   "validation": "NOT_VALIDATED"}


def _pc_json(url: str, allowed_hosts: list[str]) -> dict[str, Any]:
    import httpx
    from bso_domain.ssrf import SsrfError, assert_safe_url, pinned_sync_client

    try:
        assert_safe_url(url, allowed_hosts)
        with pinned_sync_client(30.0) as client:
            r = client.get(url)
    except SsrfError as exc:
        raise OperationError("INPUT_NOT_FETCHABLE", str(exc), retryable=False) from exc
    except httpx.HTTPError as exc:
        raise OperationError("INPUT_DOWNLOAD_RETRYABLE", f"Planetary Computer: {type(exc).__name__}", retryable=True) from exc
    if r.status_code == 429 or r.status_code >= 500:
        raise OperationError("INPUT_DOWNLOAD_RETRYABLE", f"Planetary Computer answered {r.status_code}", retryable=True)
    if r.status_code != 200:
        raise OperationError("INPUT_NOT_FETCHABLE", f"Planetary Computer has no such record ({r.status_code})", retryable=False)
    body: dict[str, Any] = r.json()
    return body


def landsat_ndvi(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    """landsat_ndvi 1.0.0: NDVI over the AOI polygon on the 30 m grid, QA_PIXEL mask, area statistics."""
    import numpy as np
    import rasterio
    import rasterio.errors
    from rasterio.features import geometry_mask
    from rasterio.warp import transform_geom
    from rasterio.windows import Window, from_bounds

    from bso_worker.ndvi_method import Calibration, ndvi_with_masks, statistics

    scene = _one_scene(spec, "landsat_ndvi 1.0.0")
    if spec.get("aoi") is None:
        raise OperationError("AOI_REQUIRED", "NDVI statistics are computed over an area; set one", retryable=False)
    item_id = scene.get("item_id") or ""
    if not _LANDSAT_ID.fullmatch(item_id):
        raise OperationError("INPUT_NOT_LANDSAT", "the input is not a Landsat 8/9 Level-2 scene", retryable=False)
    allowed = spec["allowed_hosts"]
    assets = _pc_json(f"{_PC}/stac/v1/collections/landsat-c2-l2/items/{item_id}", allowed).get("assets", {})
    declared = scene.get("representation") or {}
    hrefs, cals = [], []
    for band, key in _LANDSAT_BANDS:
        href = (assets.get(key) or {}).get("href", "")
        if not href.startswith("https://") or "?" in href:
            raise OperationError("INPUT_BAND_MISSING", f"no {key} band in the Planetary Computer copy", retryable=False)
        hrefs.append(href)
        if band == "qa":
            continue
        # The registered record and the copy must declare the same numbers: never pick one.
        mine, theirs = declared.get(key) or {}, ((assets[key].get("raster:bands") or [{}])[0])
        if any(mine.get(f) is None for f in ("scale", "offset", "nodata")):
            raise OperationError("METADATA_MISSING", f"{band}: the source does not declare scale, offset and nodata",
                                 retryable=False)
        if any(theirs.get(f) is None or abs(float(theirs[f]) - float(mine[f])) > 1e-12 for f in ("scale", "offset", "nodata")):
            raise OperationError("CALIBRATION_CONFLICT", f"{band}: the registered record and the copy declare "
                                 "different scale, offset or nodata", retryable=False)
        cals.append(Calibration(float(mine["scale"]), float(mine["offset"]), float(mine["nodata"]), "raw"))
    token = _pc_json(f"{_PC}/sas/v1/token/landsat-c2-l2", allowed).get("token")
    if not token:
        raise OperationError("INPUT_NOT_FETCHABLE", "Planetary Computer gave no read signature", retryable=False)
    out = workdir / "output.tif"
    aoi = spec["aoi"]

    def work(openers: list[Any]) -> dict[str, Any]:
        try:
            nir_ds, red_ds, qa_ds = [rasterio.open(p, driver="GTiff", opener=o) for p, o in zip(hrefs, openers, strict=True)]
        except rasterio.errors.RasterioIOError as exc:
            raise OperationError("INPUT_NOT_GEOTIFF", "a band asset is not a GeoTIFF", retryable=False) from exc
        with nir_ds as nir, red_ds as red, qa_ds as qa:
            grid = (nir.crs, nir.transform, nir.shape)
            if (red.crs, red.transform, red.shape) != grid or (qa.crs, qa.transform, qa.shape) != grid:
                raise OperationError("INPUT_GRID_MISMATCH", "red, NIR and QA are not on one grid", retryable=False)
            if not nir.crs.is_projected or nir.crs.linear_units not in ("metre", "meter"):
                raise OperationError("INPUT_GRID_UNSUPPORTED", f"{nir.crs} is not a metric projected grid", retryable=False)
            geom = transform_geom("EPSG:4326", nir.crs, aoi)
            xs, ys = zip(*(pt for poly in (geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]])
                           for ring in poly for pt in ring), strict=True)
            window = from_bounds(min(xs), min(ys), max(xs), max(ys), transform=nir.transform)
            window = window.round_offsets().round_lengths()
            if not rasterio.windows.intersect(window, Window(0, 0, nir.width, nir.height)):
                raise OperationError("AOI_OUTSIDE_SCENE", "the area does not overlap this scene", retryable=False)
            window = window.intersection(Window(0, 0, nir.width, nir.height))
            transform = nir.window_transform(window)
            shape = (int(window.height), int(window.width))
            inside = geometry_mask([geom], out_shape=shape, transform=transform, invert=True)
            nir_dn, red_dn, qa_dn = (d.read(1, window=window) for d in (nir, red, qa))
            flags = {name: (qa_dn & (1 << bit)) != 0 for name, bit in _QA_BITS.items()}
            flagged = inside & np.logical_or.reduce(list(flags.values()))
            ndvi, masks = ndvi_with_masks(nir_dn, red_dn, cals[0], cals[1], inside, qa_dn, LANDSAT_PROFILE, flagged)
            pixel = abs(transform.a * transform.e)
            stats = statistics(ndvi, masks, inside, qa_dn, pixel_area_m2=pixel, aoi_area_m2=polygon_area(geom))
            del stats["scl_area_m2_in_aoi"]  # QA flags are not scene classes
            stats["qa_flag_area_m2_in_aoi"] = {name: float((m & inside).sum()) * pixel for name, m in flags.items()}
            profile = {"driver": "GTiff", "dtype": "float32", "count": 1, "nodata": float("nan"), "width": shape[1],
                       "height": shape[0], "crs": nir.crs, "transform": transform, "tiled": True,
                       "blockxsize": 256, "blockysize": 256, "compress": "deflate"}
            with rasterio.open(out, "w", **profile) as dst:
                dst.write(ndvi, 1)
            return {"crs": str(nir.crs), "shape": list(shape), "grid": list(transform)[:6], "statistics": stats}

    info, read = _read_guarded(spec, hrefs, work, query=token)
    for item, (band, key), cal in zip(read, _LANDSAT_BANDS, (*cals, None), strict=True):
        item.update({"band": band, "asset_key": key, "version_id": scene["version_id"], "item_id": item_id,
                     "registered_href": (scene.get("assets") or {}).get(key),
                     "mirror": "Microsoft Planetary Computer copy of the same scene id",
                     "calibration": cal.as_dict() if cal else {"categorical": True}})
    return {"path": out.name, "crs": info["crs"], "shape": info["shape"], "input_details": read,
            "software": _software(),
            "method": {"profile": LANDSAT_PROFILE, "grid": {"crs": info["crs"], "transform": info["grid"]},
                       "statistics": info["statistics"]}}


# Operations a replay can re-run, and the tolerance it declares (T34).
_REPLAYABLE = {("sentinel2_ndvi", "2.0.0"): "sentinel2_ndvi_v2", ("landsat_ndvi", "1.0.0"): "landsat_ndvi", ("ndvi_difference", "1.0.0"): "ndvi_difference",
               ("missingness", "1.0.0"): "missingness"}
REPLAY_TOLERANCE = 1e-6


def replay(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    """replay 1.0.0 (T34): re-run a published result with the inputs pinned to the versions its
    manifest recorded (ETag for source reads; sha256 for staged products), then compare with the
    stored original. An input whose recorded version is gone fails with ORIGINAL_INPUT_UNAVAILABLE."""
    import numpy as np
    import rasterio

    original = spec["replay"]
    op = original["manifest"]["operation"]
    target = _REPLAYABLE.get((op["name"], op["version"]))
    if target is None:
        raise OperationError("REPLAY_UNSUPPORTED", f"{op['name']} {op['version']} cannot be replayed", retryable=False)
    pins = {d["href"]: d["etag"] for d in original["manifest"].get("input_details", []) if d.get("href") and d.get("etag")}
    run_dir = workdir / "rerun"
    run_dir.mkdir()
    for inp in spec["inputs"]:  # staged products live in the attempt directory
        if inp.get("staged"):
            (workdir / inp["staged"]).rename(run_dir / inp["staged"])
    result = globals()[target]({**spec, "parameters": op.get("parameters") or {}, "pinned_etags": pins}, run_dir)
    with rasterio.open(workdir / original["staged_original"], driver="GTiff") as a, \
         rasterio.open(run_dir / result["path"], driver="GTiff") as b:
        same_grid = (a.crs, a.transform, a.shape) == (b.crs, b.transform, b.shape)
        va, vb = a.read(1).astype(np.float64), b.read(1).astype(np.float64)
    nan_equal = same_grid and bool(np.array_equal(np.isnan(va), np.isnan(vb)))
    both = ~np.isnan(va) & ~np.isnan(vb) if same_grid else np.zeros((1,), bool)
    max_diff = float(np.abs(va[both] - vb[both]).max()) if same_grid and both.any() else (0.0 if same_grid else None)
    # The recorded numbers: statistics (NDVI, difference) or the assessment (missingness).
    def numbers(method: Any) -> Any:
        method = method or {}
        return method.get("statistics", method.get("assessment"))
    stats_then, stats_now = numbers(original["manifest"].get("method")), numbers(result.get("method"))
    report = {"original_manifest_id": original["manifest_id"], "operation": op, "tolerance": REPLAY_TOLERANCE,
              "same_grid": same_grid, "nodata_mask_equal": nan_equal, "max_abs_difference": max_diff,
              "statistics_equal": _close(stats_then, stats_now),
              "inputs_pinned": {"etag": len(pins), "sha256": sum(1 for i in spec["inputs"] if i.get("staged"))}}
    report["compared_pixels"] = int(both.sum()) if same_grid else 0
    # Nothing compared proves nothing: an all-missing result is not "reproduced".
    report["reproduced"] = bool(same_grid and nan_equal and report["compared_pixels"] > 0 and max_diff is not None
                                and max_diff <= REPLAY_TOLERANCE and report["statistics_equal"])
    (run_dir / result["path"]).rename(workdir / "output.tif")
    return {"path": "output.tif", "crs": result["crs"], "shape": result["shape"], "software": _software(),
            "input_details": result.get("input_details", []),
            "method": {"profile": {"id": "replay/1", "validation": "NOT_VALIDATED"}, "replay": report}}


def _close(a: Any, b: Any) -> bool:
    """Equal within REPLAY_TOLERANCE for numbers, exactly otherwise (nested dicts and lists)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(float(a) - float(b)) <= REPLAY_TOLERANCE * max(1.0, abs(float(a)))
    return bool(a == b)

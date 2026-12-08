"""Operations the worker can run (M02-S5). Each runs in a child process (see runner.py).

sentinel2_ndvi 1.0.0: NDVI of one Sentinel-2 L2A scene over the experiment's AOI, from the
scene's red and NIR band COGs. Only bands served over https from an allowlisted host are fetched
(SSRF guard); others (e.g. Copernicus s3:// assets, which need credentials) fail with
INPUT_NOT_FETCHABLE. The processing baseline decides the reflectance offset; when the snapshot
does not state it, the run fails instead of guessing. Whether the result is scientifically
suitable is not assessed here (invariant 3; M05).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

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


def _read_guarded(spec: dict[str, Any], hrefs: list[str], work: Any) -> tuple[Any, list[dict[str, Any]]]:
    """Run `work(openers)` with one guarded range reader per href (M04-S3) and return its result
    plus what was actually read (invariant 5). Reader failures, which GDAL wraps, are reported
    under their own codes."""
    from bso_worker.assets import DownloadError, DownloadRetryableError
    from bso_worker.rangefile import RangeReader, opener_for

    def failed(exc: DownloadError | DownloadRetryableError) -> OperationError:
        if isinstance(exc, DownloadRetryableError):
            return OperationError("INPUT_DOWNLOAD_RETRYABLE", str(exc), retryable=True)
        return OperationError("INPUT_DOWNLOAD_FAILED", str(exc), retryable=False)

    readers: list[RangeReader] = []
    try:
        try:
            for href in hrefs:
                readers.append(RangeReader(href, spec["allowed_hosts"], max_bytes=spec["max_download_bytes"]))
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

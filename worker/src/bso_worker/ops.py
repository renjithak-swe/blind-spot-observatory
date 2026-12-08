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


def sentinel2_ndvi(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    from bso_worker.assets import DownloadError, DownloadRetryableError
    from bso_worker.rangefile import RangeReader, opener_for

    if len(spec["inputs"]) != 1:
        raise OperationError("INPUT_COUNT_UNSUPPORTED",
                             f"sentinel2_ndvi 1.0.0 takes one scene; got {len(spec['inputs'])}", retryable=False)
    scene = spec["inputs"][0]
    baseline = scene.get("processing_baseline")
    if baseline is None:
        raise OperationError("METADATA_MISSING", "processing baseline not in the catalogue snapshot",
                             retryable=False)
    nir_href = _band_href(scene["assets"], _NIR_KEYS, "NIR")
    red_href = _band_href(scene["assets"], _RED_KEYS, "red")

    def _failed(exc: DownloadError | DownloadRetryableError) -> OperationError:
        if isinstance(exc, DownloadRetryableError):
            return OperationError("INPUT_DOWNLOAD_RETRYABLE", str(exc), retryable=True)
        return OperationError("INPUT_DOWNLOAD_FAILED", str(exc), retryable=False)

    # AOI window reads over HTTP ranges through the pinned client (M04-S3, D-M04-3): same SSRF
    # guard and byte budget as a whole download, a fraction of the transfer.
    out = workdir / "output.tif"
    baseline_ge_4 = float(baseline) >= 4.0
    readers: list[RangeReader] = []
    try:
        try:
            for href in (nir_href, red_href):
                readers.append(RangeReader(href, spec["allowed_hosts"], max_bytes=spec["max_download_bytes"]))
        except (DownloadError, DownloadRetryableError) as exc:
            raise _failed(exc) from exc
        nir_r, red_r = readers
        try:
            info = ndvi_window(nir_href, red_href, spec.get("aoi"), baseline_ge_4, out,
                               openers=(opener_for(nir_r, nir_href), opener_for(red_r, red_href)))
        except Exception as exc:
            cause = nir_r.failure or red_r.failure  # GDAL wraps what the reader raised
            if cause is not None:
                raise _failed(cause) from exc
            raise
        read = [{"band": band, "href": href, **r.identity()}  # what was actually read (invariant 5)
                for band, href, r in (("nir", nir_href, nir_r), ("red", red_href, red_r))]
    finally:
        for r in readers:
            r.dispose()
    import rasterio

    for item in read:
        item.update({"version_id": scene["version_id"], "processing_baseline": str(baseline),
                     "reflectance_offset": "-1000" if baseline_ge_4 else "0"})
    return {"path": out.name, **info, "input_details": read,
            "software": {"gdal": rasterio.__gdal_version__, "rasterio": rasterio.__version__}}

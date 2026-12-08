"""Transfer benchmark for D-F-12 / M04-S3: AOI window read of real Earth Search bands by method.

    cd worker && PYTHONPATH=src uv run --frozen python ../scripts/bench_cog_window.py METHOD BANDS
    METHOD: vsicurl (GDAL's own curl, outside the SSRF guard: measurement only)
            pinned  (bso_worker.rangefile.RangeReader: the guarded path)
            full    (bso_worker.assets.download_cog whole file, then a local window read: today's path)
    BANDS:  comma list, e.g. B04,B08 or SCL

Run one method per process so peak RSS belongs to that method. Prints a sha256 of each window's
pixels so methods can be compared for equal pixels.
"""

from __future__ import annotations

import os
import resource
import time
from pathlib import Path

os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif")

import rasterio  # noqa: E402 (GDAL options must be set first)
from rasterio.warp import transform_bounds  # noqa: E402
from rasterio.windows import from_bounds  # noqa: E402

BASE = ("/vsicurl/https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/"
        "43/P/GQ/2026/11/S2C_T43PGQ_20261123T052047_L2A/")
AOI = (77.655, 12.925, 77.68, 12.945)  # scripts/storage_check.py AOI (west, south, east, north)


def read_bytes() -> int:
    """Bytes this process has read through read() syscalls, sockets included (upper bound)."""
    fields = dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
    return int(fields["rchar"])


HOSTS = ["e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com"]


def _window(src: rasterio.io.DatasetReader) -> tuple[str, str]:
    import hashlib
    bounds = transform_bounds("EPSG:4326", src.crs, *AOI)
    window = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
    data = src.read(1, window=window)
    return f"{data.shape[1]}x{data.shape[0]} px of {src.width}x{src.height}", hashlib.sha256(data.tobytes()).hexdigest()[:16]


def main(method: str, bands: list[str]) -> None:
    import asyncio
    import sys
    import tempfile

    io0, t0 = read_bytes(), time.monotonic()
    exact = 0
    for band in bands:
        url = BASE.removeprefix("/vsicurl/") + band + ".tif"
        if method == "vsicurl":
            with rasterio.open(BASE + band + ".tif") as src:
                shape, digest = _window(src)
        elif method == "pinned":
            from bso_worker.rangefile import RangeReader, opener_for
            r = RangeReader(url, HOSTS, max_bytes=64 * 1024 * 1024)
            try:
                with rasterio.open(url, driver="GTiff", opener=opener_for(r, url)) as src:
                    shape, digest = _window(src)
                exact += r.bytes_read
                print(f"  {band}: {r.requests} range requests, etag {r.etag}")
            finally:
                r.dispose()
        elif method == "full":
            from bso_worker.assets import download_cog
            path, _sha = asyncio.run(download_cog(url, HOSTS, tempfile.mkdtemp(), max_bytes=400 * 1024 * 1024))
            exact += path.stat().st_size
            with rasterio.open(path, driver="GTiff") as src:
                shape, digest = _window(src)
            path.unlink()
        else:
            sys.exit(f"unknown method {method}")
        print(f"{band}: window {shape}; pixels sha256 {digest}")
    seconds, read_mb = time.monotonic() - t0, (read_bytes() - io0) / 1e6
    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    counted = f"{exact / 1e6:.2f} MB counted by the reader" if exact else f"<= {read_mb:.2f} MB (read() upper bound)"
    print(f"{method}: {counted} in {seconds:.1f} s, peak RSS {peak_mb:.0f} MB")


if __name__ == "__main__":
    import sys
    main(sys.argv[1], sys.argv[2].split(","))

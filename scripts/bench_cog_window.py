"""Transfer benchmark for D-F-12: AOI window read of B04/B08 over HTTP range requests (GDAL /vsicurl/)
versus the worker's whole-band download. Reads public Earth Search objects on the host, outside the
worker's SSRF-guarded path; it is a measurement, not a processing route.

    cd worker && uv run --frozen python -I ../scripts/bench_cog_window.py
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


def main() -> None:
    io0, t0 = read_bytes(), time.monotonic()
    for band in ("B04", "B08"):
        with rasterio.open(BASE + band + ".tif") as src:
            bounds = transform_bounds("EPSG:4326", src.crs, *AOI)
            window = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
            data = src.read(1, window=window)
            print(f"{band}: window {data.shape[1]}x{data.shape[0]} px of {src.width}x{src.height}")
    seconds, read_mb = time.monotonic() - t0, (read_bytes() - io0) / 1e6
    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"read <= {read_mb:.2f} MB in {seconds:.1f} s, peak RSS {peak_mb:.0f} MB")


if __name__ == "__main__":
    main()

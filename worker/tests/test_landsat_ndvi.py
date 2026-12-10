"""landsat_ndvi: calibrated NDVI, QA bits excluded, the signature sent but never recorded."""
import io
import json
import socket
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from bso_worker import ops
from bso_worker.errors import OperationError

HOST = "data.example"
ITEM = "LC09_L2SP_144045_20261205_02_T1"
BAND = {"scale": 2.75e-05, "offset": -0.2, "nodata": 0}
SECRET = "sv=1&sig=SECRET"


def _tif(value: np.ndarray) -> bytes:
    with rasterio.MemoryFile() as mf:
        with mf.open(driver="GTiff", width=64, height=64, count=1, dtype="uint16", crs="EPSG:32643",
                     transform=from_origin(600000, 1450000, 30, 30)) as ds:
            ds.write(value, 1)
        return bytes(mf.read())


def _run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, declared: dict[str, Any] = BAND) -> tuple[dict[str, Any], list[str]]:
    qa = np.zeros((64, 64), dtype=np.uint16)
    qa[:, 32:] = 1 << 3  # east half is cloud
    # reflectance 0.3 and 0.1
    files = {"/nir08.tif": _tif(np.full((64, 64), 18182, dtype=np.uint16)),
             "/red.tif": _tif(np.full((64, 64), 10909, dtype=np.uint16)), "/qa_pixel.tif": _tif(qa)}
    seen: list[str] = []

    def handle(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        data = files[req.url.path]
        start, end = (int(x) for x in req.headers["range"].removeprefix("bytes=").split("-"))
        end = min(end, len(data) - 1)
        return httpx.Response(206, content=data[start:end + 1], headers={
            "content-range": f"bytes {start}-{end}/{len(data)}", "etag": f'"{req.url.path}"'})

    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))])
    monkeypatch.setattr("bso_worker.rangefile.pinned_sync_client", lambda t: httpx.Client(transport=httpx.MockTransport(handle)))
    assets = {k: {"href": f"https://{HOST}/{k}.tif", "raster:bands": [BAND]} for k in ("nir08", "red", "qa_pixel")}
    monkeypatch.setattr(ops, "_pc_json", lambda url, hosts: {"token": SECRET} if "/token/" in url else {"assets": assets})
    x0, y0, x1, y1 = 600000, 1450000 - 64 * 30, 600000 + 64 * 30, 1450000
    from rasterio.warp import transform_geom
    aoi = transform_geom("EPSG:32643", "EPSG:4326", {"type": "Polygon", "coordinates": [[(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]]})
    spec = {"inputs": [{"version_id": "v", "item_id": ITEM, "assets": {"red": "s3://usgs-landsat/red.TIF"},
                        "representation": {"nir08": declared, "red": declared}}],
            "allowed_hosts": [HOST], "max_download_bytes": 1 << 22, "aoi": aoi}
    return ops.landsat_ndvi(spec, tmp_path), seen


def test_ndvi_is_calibrated_cloud_is_excluded_and_the_signature_is_not_recorded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    res, seen = _run(monkeypatch, tmp_path)
    st = res["method"]["statistics"]
    assert abs(st["ndvi"]["mean_area_weighted"] - 0.5) < 1e-3
    assert 0.45 < st["usable_coverage"] < 0.55 and st["excluded_area_m2"]["qa_flagged"] > 0
    assert st["qa_flag_area_m2_in_aoi"]["cloud"] > 0 and "scl_area_m2_in_aoi" not in st
    assert all(u.endswith(SECRET) for u in seen)
    assert "SECRET" not in json.dumps(res, default=str)
    assert res["input_details"][1]["registered_href"].startswith("s3://usgs-landsat/")


def test_a_declaration_that_differs_from_the_copy_blocks_the_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    with pytest.raises(OperationError) as e:
        _run(monkeypatch, tmp_path, declared={**BAND, "offset": 0.0})
    assert e.value.code == "CALIBRATION_CONFLICT"

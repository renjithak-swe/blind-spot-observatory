"""The production sentinel2_ndvi operation, without network: input rules and the raster step."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import rasterio
from bso_worker.errors import OperationError
from bso_worker.ops import ndvi_window, sentinel2_ndvi
from rasterio.transform import from_origin


def _band(path: Path, value: int) -> Path:
    data = np.full((64, 64), value, dtype=np.uint16)
    data[0, 0] = 0  # nodata pixel
    with rasterio.open(path, "w", driver="GTiff", width=64, height=64, count=1, dtype="uint16",
                       crs="EPSG:32643", transform=from_origin(600000, 1430000, 10, 10)) as ds:
        ds.write(data, 1)
    return path


def test_ndvi_over_the_aoi_window(tmp_path: Path) -> None:
    nir, red = _band(tmp_path / "nir.tif", 4000), _band(tmp_path / "red.tif", 2000)
    with rasterio.open(nir) as ds:
        from rasterio.warp import transform_bounds
        w, s, e, n = transform_bounds(ds.crs, "EPSG:4326", 600000, 1429760, 600160, 1430000)
    aoi = {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}
    info = ndvi_window(nir, red, aoi, False, tmp_path / "out.tif")
    with rasterio.open(tmp_path / "out.tif") as out:
        arr = out.read(1)
        assert out.crs.to_string() == "EPSG:32643" and arr.dtype == np.float32
    assert info["shape"] == list(arr.shape) and arr.shape[0] < 64 and arr.shape[1] < 64  # windowed
    assert np.isnan(arr[0, 0])  # nodata stays unknown, never zero (invariant 1)
    assert np.allclose(arr[1, 1], (0.4 - 0.2) / (0.4 + 0.2))


def test_a_vrt_disguised_as_a_band_is_refused(tmp_path: Path) -> None:
    red = _band(tmp_path / "red.tif", 2000)
    evil = tmp_path / "nir.tif"
    evil.write_text('<VRTDataset rasterXSize="64" rasterYSize="64"><VRTRasterBand dataType="UInt16" band="1">'
                    '<SimpleSource><SourceFilename>/vsicurl/http://169.254.169.254/x.tif</SourceFilename>'
                    '</SimpleSource></VRTRasterBand></VRTDataset>')
    with pytest.raises(OperationError) as err:
        ndvi_window(evil, red, None, False, tmp_path / "out.tif")
    assert err.value.code == "INPUT_NOT_GEOTIFF"


@pytest.mark.parametrize(("inputs", "code"), [
    ([], "INPUT_COUNT_UNSUPPORTED"),
    ([{"processing_baseline": "05.10", "assets": {}}] * 2, "INPUT_COUNT_UNSUPPORTED"),
    ([{"processing_baseline": None, "assets": {}}], "METADATA_MISSING"),
    ([{"processing_baseline": "05.10", "assets": {"B08": "s3://eodata/x.jp2", "B04": "s3://eodata/y.jp2"}}],
     "INPUT_NOT_FETCHABLE"),
    ([{"processing_baseline": "05.10", "assets": {"nir": "https://h/x.tif"}}], "INPUT_BAND_MISSING"),
])
def test_input_rules(tmp_path: Path, inputs: list, code: str) -> None:
    spec = {"inputs": inputs, "allowed_hosts": [], "max_download_bytes": 1, "aoi": None}
    with pytest.raises(OperationError) as err:
        sentinel2_ndvi(spec, tmp_path)
    assert err.value.code == code and not err.value.retryable

"""Elevation summary: tile addressing, statistics inside the polygon only, and missing tiles."""
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_bounds

from bso.modules.terrain import router as terrain


def _tile(path: Path) -> str:
    # 1° tile at N12 E077: the west half is 100 m, the east half 300 m.
    data = np.full((100, 100), 100.0, dtype="float32")
    data[:, 50:] = 300.0
    with rasterio.open(path, "w", driver="GTiff", width=100, height=100, count=1, dtype="float32", crs="EPSG:4326",
                       transform=from_bounds(77, 12, 78, 13, 100, 100)) as dst:
        dst.write(data, 1)
    return str(path)


def _box(w: float, s: float, e: float, n: float) -> dict:
    return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}


def test_tile_address_uses_the_south_west_corner_and_hemisphere() -> None:
    assert terrain.tile_url(12, 77).endswith("/Copernicus_DSM_COG_10_N12_00_E077_00_DEM/Copernicus_DSM_COG_10_N12_00_E077_00_DEM.tif")
    assert "_S03_00_W060_00_" in terrain.tile_url(-3, -60)
    assert terrain.tile_url(12, 77).startswith("https://copernicus-dem-30m.s3.amazonaws.com/")


def test_statistics_cover_only_the_polygon(tmp_path: Path) -> None:
    path = _tile(tmp_path / "t.tif")
    west_only = terrain.summarise(_box(77.1, 12.1, 77.4, 12.9), lambda *_: path)
    assert (west_only["status"], west_only["min_m"], west_only["max_m"], west_only["relief_m"]) == ("ok", 100.0, 100.0, 0.0)
    both = terrain.summarise(_box(77.3, 12.1, 77.7, 12.9), lambda *_: path)
    assert (both["min_m"], both["max_m"], both["relief_m"]) == (100.0, 300.0, 200.0)


def test_a_missing_tile_is_no_data_never_zero_height(tmp_path: Path, monkeypatch) -> None:  # noqa: ANN001
    def gone(*_: object, **__: object) -> None:
        raise rasterio.errors.RasterioIOError("HTTP response code: 404")

    monkeypatch.setattr(terrain.rasterio, "open", gone)
    r = terrain.summarise(_box(0.1, 0.1, 0.2, 0.2))
    assert r["status"] == "no_data" and r["min_m"] is None and r["tiles_missing"] == 1

"""M06 golden fixtures (T06): six exclusive classes, fractional AOI weights, 20 m SCL onto 10 m by
nearest neighbour, footprint and raster edges, and closure of the area partition."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from bso_worker import missingness as mi
from bso_worker.errors import OperationError
from bso_worker.ndvi_method import Calibration

CAL = Calibration(scale=1e-4, offset=0.0, nodata=0.0, representation="pre_adjusted")
POLICY = mi.POLICIES["s2-l2a-missingness/1"]
CRS = "EPSG:32643"
X0, Y0 = 500_000.0, 1_430_000.0  # raster origin (top left), UTM 43N


def test_precedence_first_rule_wins_and_classes_are_exclusive() -> None:
    nir = np.array([[0, 3000, 3000, 3000, 3000, 3000]], dtype=float)
    red = np.array([[1000, 1000, 1000, 1000, 1000, 1000]], dtype=float)
    #            nodata+cloud  cloud  saturated  SCL 0  unavailable  vegetation
    scl = np.array([[9, 9, 1, 0, mi.SCL_UNAVAILABLE, 4]], dtype=np.uint8)
    got = [mi.CLASSES[c] for c in mi.classify(nir, red, scl, CAL, CAL, POLICY)[0]]
    assert got == ["nodata", "obscured", "invalid_for_method", "unknown", "unknown", "valid"]
    neg = mi.classify(np.array([[3000.0]]), np.array([[-50.0]]), np.array([[4]], np.uint8), CAL, CAL, POLICY)
    assert mi.CLASSES[int(neg[0, 0])] == "invalid_for_method"  # negative reflectance, not "valid"


def test_coverage_fraction_is_the_share_of_each_pixel() -> None:
    fine = np.zeros((4, 4), bool)
    fine[:, :1] = True  # left half of each left-hand pixel (2x2 subsampling)
    assert mi.coverage_fraction(fine, 2).tolist() == [[0.5, 0.0], [0.5, 0.0]]


def test_a_partition_that_does_not_close_is_refused() -> None:
    frac = np.ones((2, 2))
    cls = np.full((2, 2), mi.CODE["valid"], np.uint8)
    record, _ = mi.assess(frac, frac, cls, 100.0, 400.0, POLICY)
    assert record["closure"]["relative_error"] == 0 and record["class_area_m2"]["valid"] == 400
    with pytest.raises(ValueError, match="closure error"):
        mi.assess(frac, frac, cls, 100.0, 500.0, POLICY)  # 20 % of the area unaccounted for


def _tif(path: Path, arr: np.ndarray, res: float, dtype: str) -> None:
    import rasterio
    from rasterio.transform import from_origin
    with rasterio.open(path, "w", driver="GTiff", dtype=dtype, count=1, width=arr.shape[1], height=arr.shape[0],
                       crs=CRS, transform=from_origin(X0, Y0, res, res)) as d:
        d.write(arr.astype(dtype), 1)


def _lonlat(ring_utm: list[tuple[float, float]]) -> dict:
    from rasterio.warp import transform_geom
    return transform_geom(CRS, "EPSG:4326", {"type": "Polygon", "coordinates": [ring_utm]}, precision=-1)


def _rect(x1: float, y1: float, x2: float, y2: float) -> dict:
    return _lonlat([(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)])


def test_golden_scene_areas_close_and_match_the_hand_count(tmp_path: Path) -> None:
    """8x8 pixels at 10 m; SCL 4x4 at 20 m. The AOI (80 m x 60 m) runs 15 m past the raster's right
    edge and its edges cut pixels in half; the footprint covers x <= +40 m only. Expected areas:
    nodata 300 (NIR nodata column, AOI part 5 m wide), obscured 100, invalid 400, unknown 400,
    valid 300 (SCL column 1, rows clipped by the AOI), outside footprint 3300; total 4800 = AOI."""
    from bso_worker.ops import missingness_raster

    nir = np.full((8, 8), 3000.0)
    nir[:, 1] = 0  # x 10..20 m: nodata
    red = np.full((8, 8), 1000.0)
    scl = np.full((4, 4), 4)
    scl[:, 1] = [9, 1, 0, 4]  # x 20..40 m by 20 m rows: cloud, saturated, no classification, vegetation
    paths = [tmp_path / n for n in ("nir.tif", "red.tif", "scl.tif")]
    _tif(paths[0], nir, 10, "uint16")
    _tif(paths[1], red, 10, "uint16")
    _tif(paths[2], scl, 20, "uint8")
    aoi = _rect(X0 + 15, Y0 - 75, X0 + 95, Y0 - 15)
    footprint = _rect(X0 - 100, Y0 - 300, X0 + 40, Y0 + 100)
    info = missingness_raster(tuple(str(p) for p in paths), [None, None, None], aoi, footprint, (CAL, CAL),
                              POLICY, tmp_path / "out.tif")
    a = info["assessment"]
    want = {"outside_footprint": 3300, "nodata": 300, "obscured": 100, "invalid_for_method": 400,
            "unknown": 400, "valid": 300}
    for name, area in want.items():
        assert a["class_area_m2"][name] == pytest.approx(area, abs=3), name
    assert a["aoi_area_m2"] == pytest.approx(4800, rel=1e-3)
    assert a["closure"]["relative_error"] <= POLICY["closure_tolerance"]
    assert info["shape"] == [7, 9]  # the AOI's whole bounding box, past the raster edge

    import rasterio
    with rasterio.open(tmp_path / "out.tif") as d:
        display = d.read(1)
    # 20 m SCL cells land on 2x2 blocks of 10 m pixels (nearest): column x 20..40 m, row y -20..-40 m.
    assert {int(v) for v in display[1:3, 1:3].ravel()} == {mi.CODE["invalid_for_method"]}
    assert set(np.unique(display)) <= {0, *mi.CLASSES}


def test_missing_footprint_is_refused_not_guessed(tmp_path: Path) -> None:
    from bso_worker import ops
    spec = {"inputs": [{"version_id": "v", "assets": {}, "footprint": None}], "aoi": _rect(X0, Y0 - 10, X0 + 10, Y0),
            "parameters": {}}
    with pytest.raises(OperationError) as err:
        ops.missingness(spec, tmp_path)
    assert err.value.code == "FOOTPRINT_MISSING"

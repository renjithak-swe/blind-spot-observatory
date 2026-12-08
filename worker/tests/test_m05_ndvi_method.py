"""Golden arrays for sentinel2_ndvi 2.0.0 (M05; T04, T33)."""

from __future__ import annotations

import numpy as np
import pytest
from bso_worker.errors import OperationError
from bso_worker.ndvi_method import METHOD_PROFILES, calibration, ndvi_with_masks, statistics

RAW = {"scale": 0.0001, "offset": -0.1, "nodata": 0}
PRE = {"scale": 0.0001, "offset": 0.0, "nodata": 0}
STRICT = METHOD_PROFILES["strict"]


def run(nir, red, cal, scl=None, inside=None):
    nir, red = np.array([nir], dtype=np.uint16), np.array([red], dtype=np.uint16)
    inside = np.ones(nir.shape, bool) if inside is None else np.array([inside])
    scl = np.full(nir.shape, 4, np.uint8) if scl is None else np.array([scl], dtype=np.uint8)
    return ndvi_with_masks(nir, red, cal, cal, inside, scl, STRICT)


def test_raw_and_pre_adjusted_assets_give_the_same_reflectance_once() -> None:
    raw = calibration(RAW, "05.13", "nir")
    pre = calibration(PRE, "05.13", "nir")
    assert (raw.representation, pre.representation) == ("raw", "pre_adjusted")
    a, _ = run([5000], [2000], raw)   # 0.4 and 0.1 reflectance
    b, _ = run([4000], [1000], pre)   # the same surface, offset already removed
    assert a[0, 0] == pytest.approx(0.6, abs=1e-6) and b[0, 0] == pytest.approx(0.6, abs=1e-6)
    # Applying the baseline offset on top of the declared one would give (0.3-0.0)/0.3 = 1.0.
    assert a[0, 0] != pytest.approx(1.0, abs=1e-3)


@pytest.mark.parametrize(("declared", "baseline", "code"), [
    ({"scale": 0.0001, "offset": -0.1}, "05.13", "METADATA_MISSING"),           # no nodata
    ({"scale": 0.0001, "nodata": 0}, "05.13", "METADATA_MISSING"),              # no offset
    (None, "05.13", "METADATA_MISSING"),                                         # no raster:bands
    (RAW, None, "METADATA_MISSING"),                                             # no baseline
    ({**RAW, "offset": -0.1}, "03.01", "CALIBRATION_CONFLICT"),                  # offset before it existed
    ({**RAW, "offset": -0.2}, "05.13", "CALIBRATION_CONFLICT"),
    ({**RAW, "scale": 1.0}, "05.13", "CALIBRATION_CONFLICT"),                    # not reflectance DN
])
def test_missing_or_conflicting_metadata_blocks(declared, baseline, code) -> None:
    with pytest.raises(OperationError) as err:
        calibration(declared, baseline, "red")
    assert err.value.code == code


def test_each_exclusion_has_its_own_reason_and_unknown_is_not_zero() -> None:
    cal = calibration(RAW, "05.13", "nir")
    ndvi, m = run(nir=[5000, 0, 5000, 1000, 5000, 5000], red=[2000, 3000, 500, 1000, 2000, 2000], cal=cal,
                  scl=[4, 4, 4, 4, 9, 4], inside=[True, True, True, True, True, False])
    assert ndvi[0, 0] == pytest.approx(0.6, abs=1e-6)
    assert np.isnan(ndvi[0, 1:]).all()          # never 0 for an excluded pixel
    assert m["nodata"][0].tolist() == [False, True, False, False, False, False]
    assert m["negative_reflectance"][0, 2] and m["negative_reflectance"][0, 1]  # DN 0 is also below the offset
    assert m["zero_denominator"][0].tolist() == [False, False, False, True, False, False]
    assert m["scl_invalid"][0].tolist() == [False, False, False, False, True, False]
    assert not any(mask[0, 5] for mask in m.values())  # outside the AOI: not counted under any reason


def test_area_statistics_use_the_aoi_and_pixel_area_not_scene_cloud_cover() -> None:
    cal = calibration(RAW, "05.13", "nir")
    ndvi, m = run(nir=[5000, 6000, 5000, 5000], red=[2000, 1500, 2000, 2000], cal=cal,
                  scl=[4, 4, 9, 9], inside=[True, True, True, False])
    inside = np.array([[True, True, True, False]])
    s = statistics(ndvi, m, inside, np.array([[4, 4, 9, 9]], np.uint8), pixel_area_m2=100.0, aoi_area_m2=310.0)
    assert s["valid_area_m2"] == 200.0 and s["aoi_pixel_area_m2"] == 300.0
    assert s["usable_coverage"] == pytest.approx(200 / 310)       # over the polygon's own area
    assert s["scl_area_m2_in_aoi"] == {"vegetation": 200.0, "cloud_high_probability": 100.0}  # outside pixel not counted
    assert s["ndvi"]["mean_area_weighted"] == pytest.approx((0.6 + 0.45 / 0.55) / 2, abs=1e-6)


def test_nothing_valid_reports_no_ndvi_rather_than_zero() -> None:
    cal = calibration(RAW, "05.13", "nir")
    ndvi, m = run([5000], [2000], cal, scl=[9])
    s = statistics(ndvi, m, np.ones((1, 1), bool), np.array([[9]], np.uint8), 100.0, 100.0)
    assert s["ndvi"] is None and s["valid_area_m2"] == 0.0 and s["usable_coverage"] == 0.0


def test_difference_uses_only_pixels_valid_in_both_and_counts_what_is_missing() -> None:
    from bso_worker.ndvi_method import difference_statistics

    nan = np.nan
    earlier = np.array([[0.2, 0.5, nan, nan, nan]], np.float32)
    later = np.array([[0.6, nan, 0.3, nan, nan]], np.float32)
    inside = np.array([[True, True, True, True, False]])     # the last pixel is outside the AOI
    diff, s = difference_statistics(earlier, later, inside, pixel_area_m2=100.0)
    assert diff[0, 0] == pytest.approx(0.4, abs=1e-6)
    assert np.isnan(diff[0, 1:]).all()                       # missing is not "unchanged" (0)
    assert s["common_valid_area_m2"] == 100.0
    assert s["missing_area_m2"] == {"in_earlier_only": 100.0, "in_later_only": 100.0, "in_both": 100.0}
    assert s["difference"]["mean_area_weighted"] == pytest.approx(0.4, abs=1e-6)


def _product(path, values, transform) -> None:
    import rasterio

    with rasterio.open(path, "w", driver="GTiff", dtype="float32", count=1, width=values.shape[1],
                       height=values.shape[0], crs="EPSG:32643", transform=transform, nodata=float("nan")) as d:
        d.write(values.astype(np.float32), 1)


def test_replay_reproduces_a_stored_difference_and_detects_a_different_one(tmp_path) -> None:
    """T34 for staged products: same inputs (by sha256) -> same result within tolerance."""
    import shutil

    from bso_worker import ops
    from rasterio.transform import from_origin

    t = from_origin(600000, 1440000, 10, 10)
    aoi = {"type": "Polygon", "coordinates": [[[75.8, 13.2], [76.1, 13.2], [76.1, 12.9], [75.8, 12.9], [75.8, 13.2]]]}
    src = tmp_path / "src"
    src.mkdir()
    _product(src / "a.tif", np.array([[0.2, 0.4], [np.nan, 0.5]]), t)
    _product(src / "b.tif", np.array([[0.3, 0.1], [0.2, np.nan]]), t)

    def stage(d):
        d.mkdir()
        shutil.copy(src / "a.tif", d / "input_0.tif")
        shutil.copy(src / "b.tif", d / "input_1.tif")
        product = {"sha256": "x", "s3_uri": "s3://bso-products/x"}
        return [{"version_id": "a", "order": 0, "staged": "input_0.tif", "product": product},
                {"version_id": "b", "order": 1, "staged": "input_1.tif", "product": product}]

    first = tmp_path / "first"
    original = ops.ndvi_difference({"inputs": stage(first), "aoi": aoi}, first)
    manifest = {"operation": {"name": "ndvi_difference", "version": "1.0.0", "parameters": {}},
                "input_details": original["input_details"], "method": original["method"]}

    def replay(name, tamper=False):
        d = tmp_path / name
        inputs = stage(d)
        shutil.copy(first / "output.tif", d / "original.tif")
        if tamper:
            _product(d / "original.tif", np.array([[0.9, 0.1], [np.nan, np.nan]]), t)
        return ops.replay({"inputs": inputs, "aoi": aoi, "replay": {"manifest_id": "m", "manifest": manifest,
                                                                     "staged_original": "original.tif"}}, d)

    assert original["method"]["statistics"]["common_valid_area_m2"] == 200.0  # the AOI covers the pixels
    ok = replay("again")["method"]["replay"]
    assert ok["reproduced"] and ok["max_abs_difference"] == 0.0 and ok["statistics_equal"]
    assert ok["inputs_pinned"] == {"etag": 0, "sha256": 2}
    bad = replay("tampered", tamper=True)["method"]["replay"]
    assert not bad["reproduced"] and bad["max_abs_difference"] > 0.1


def test_difference_refuses_an_earlier_that_is_not_earlier(tmp_path) -> None:
    from bso_worker import ops
    from bso_worker.errors import OperationError

    product = {"sha256": "x", "s3_uri": "s3://bso-products/x"}
    spec = {"aoi": {}, "inputs": [
        {"version_id": "a", "order": 0, "staged": "a.tif", "product": product, "source_acquired_at": "2026-11-23 05:25:19+00"},
        {"version_id": "b", "order": 1, "staged": "b.tif", "product": product, "source_acquired_at": "2026-10-29 05:22:35+00"}]}
    with pytest.raises(OperationError) as err:
        ops.ndvi_difference(spec, tmp_path)
    assert err.value.code == "INPUT_ORDER_INVALID"

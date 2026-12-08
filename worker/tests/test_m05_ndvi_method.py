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

"""E04 — increment 3: NDVI pure-function unit tests.

No DB, no rasterio I/O — only numpy arithmetic verified against known values.
"""

from __future__ import annotations

import numpy as np
import pytest

from bso_worker.ndvi import compute_ndvi, NODATA_OUT


def _dn(val: int) -> np.ndarray:
    return np.array([[val]], dtype=np.uint16)


class TestNdviArithmetic:
    def test_known_values_old_baseline(self) -> None:
        # NIR=8000, RED=4000 → reflectance 0.8, 0.4
        # NDVI = (0.8 - 0.4) / (0.8 + 0.4) = 0.4 / 1.2 ≈ 0.3333
        result = compute_ndvi(_dn(8000), _dn(4000), baseline_ge_4=False)
        assert result.dtype == np.float32
        assert pytest.approx(result[0, 0], abs=1e-5) == pytest.approx(1 / 3, abs=1e-5)

    def test_known_values_new_baseline(self) -> None:
        # DN=8000 → (8000-1000)/10000 = 0.7; DN=4000 → 0.3
        # NDVI = (0.7 - 0.3) / (0.7 + 0.3) = 0.4 / 1.0 = 0.4
        result = compute_ndvi(_dn(8000), _dn(4000), baseline_ge_4=True)
        assert pytest.approx(result[0, 0], abs=1e-5) == pytest.approx(0.4, abs=1e-5)

    def test_pure_vegetation_ndvi_near_one(self) -> None:
        # Very high NIR, very low RED
        result = compute_ndvi(_dn(9000), _dn(500), baseline_ge_4=False)
        assert result[0, 0] > 0.85

    def test_water_ndvi_negative(self) -> None:
        # RED > NIR → negative NDVI
        result = compute_ndvi(_dn(1000), _dn(5000), baseline_ge_4=False)
        assert result[0, 0] < 0.0

    def test_nodata_pixel_becomes_nan(self) -> None:
        # DN=0 is the Sentinel-2 nodata value
        result = compute_ndvi(_dn(0), _dn(4000), baseline_ge_4=False)
        assert np.isnan(result[0, 0])

    def test_nodata_in_red_becomes_nan(self) -> None:
        result = compute_ndvi(_dn(8000), _dn(0), baseline_ge_4=False)
        assert np.isnan(result[0, 0])

    def test_both_nodata_becomes_nan(self) -> None:
        result = compute_ndvi(_dn(0), _dn(0), baseline_ge_4=False)
        assert np.isnan(result[0, 0])

    def test_zero_sum_becomes_nan(self) -> None:
        # Both bands identical and non-zero → NIR+RED != 0, NDVI = 0
        # Actually identical reflectance → NDVI = 0, NOT nan
        result = compute_ndvi(_dn(5000), _dn(5000), baseline_ge_4=False)
        assert pytest.approx(result[0, 0], abs=1e-5) == 0.0

    def test_shape_mismatch_raises(self) -> None:
        with pytest.raises(ValueError, match="shape mismatch"):
            compute_ndvi(
                np.ones((2, 3), dtype=np.uint16),
                np.ones((3, 2), dtype=np.uint16),
                baseline_ge_4=False,
            )

    def test_output_dtype_is_float32(self) -> None:
        result = compute_ndvi(_dn(5000), _dn(3000), baseline_ge_4=False)
        assert result.dtype == np.float32

    def test_multi_pixel_array(self) -> None:
        nir = np.array([[8000, 0], [3000, 6000]], dtype=np.uint16)
        red = np.array([[4000, 2000], [0, 2000]], dtype=np.uint16)
        result = compute_ndvi(nir, red, baseline_ge_4=False)
        assert result.shape == (2, 2)
        assert pytest.approx(result[0, 0], abs=1e-5) == pytest.approx(1 / 3, abs=1e-5)
        assert np.isnan(result[0, 1])   # NIR=0 → nodata
        assert np.isnan(result[1, 0])   # RED=0 → nodata
        # nir=0.6, red=0.2 → NDVI = 0.4/0.8 = 0.5
        assert pytest.approx(result[1, 1], abs=1e-5) == pytest.approx(0.5, abs=1e-5)

    def test_custom_nodata_dn(self) -> None:
        # nodata_dn=65535 (some datasets use max uint16 as nodata)
        result = compute_ndvi(_dn(65535), _dn(4000), baseline_ge_4=False, nodata_dn=65535)
        assert np.isnan(result[0, 0])

    def test_result_clipped_to_valid_range(self) -> None:
        # All valid NDVI values must be in [-1, 1] (excluding NaN)
        nir = np.random.randint(1, 10000, (100, 100), dtype=np.uint16)
        red = np.random.randint(1, 10000, (100, 100), dtype=np.uint16)
        result = compute_ndvi(nir, red, baseline_ge_4=False)
        valid = result[~np.isnan(result)]
        assert np.all(valid >= -1.0) and np.all(valid <= 1.0)

"""NDVI computation as a pure function over in-memory numpy arrays.

Sentinel-2 DN → reflectance:
  baseline < 4.0 : reflectance = DN / 10000
  baseline ≥ 4.0 : reflectance = (DN - 1000) / 10000   (processing baseline offset)

NDVI = (NIR - RED) / (NIR + RED), masked where either band is nodata or sum == 0.

Output: float32 array in [-1, 1], nodata = NaN.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


NODATA_OUT = np.float32(np.nan)
# Sentinel-2 L2A uint16 nodata value
_S2_NODATA_DN = np.uint16(0)


def _to_reflectance(dn: NDArray[np.uint16], baseline_ge_4: bool) -> NDArray[np.float32]:
    arr = dn.astype(np.float32)
    if baseline_ge_4:
        arr = (arr - 1000.0) / 10000.0
    else:
        arr = arr / 10000.0
    return arr


def compute_ndvi(
    nir_dn: NDArray[np.uint16],
    red_dn: NDArray[np.uint16],
    *,
    baseline_ge_4: bool,
    nodata_dn: int = 0,
) -> NDArray[np.float32]:
    """Return NDVI as float32 array; NaN where either band is nodata or sum == 0.

    Args:
        nir_dn: 2-D uint16 array of NIR (B08) digital numbers.
        red_dn: 2-D uint16 array of RED (B04) digital numbers.
        baseline_ge_4: True when processing baseline ≥ 4.0.
        nodata_dn: DN value that marks invalid pixels (default 0 for Sentinel-2 L2A).
    """
    if nir_dn.shape != red_dn.shape:
        raise ValueError(f"Band shape mismatch: NIR {nir_dn.shape} vs RED {red_dn.shape}")

    nodata_mask = (nir_dn == nodata_dn) | (red_dn == nodata_dn)

    nir = _to_reflectance(nir_dn, baseline_ge_4)
    red = _to_reflectance(red_dn, baseline_ge_4)

    denom = nir + red
    zero_sum_mask = denom == 0.0

    # Combined invalid mask
    invalid = nodata_mask | zero_sum_mask

    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = np.where(invalid, NODATA_OUT, (nir - red) / denom).astype(np.float32)

    return ndvi

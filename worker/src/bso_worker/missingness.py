"""Spatial missingness (M06): where, inside an area, one observation can or cannot be used, and why.

Six mutually exclusive classes partition the area of interest. Each 10 m pixel carries a fractional
weight (the share of its area inside the AOI polygon, and inside AOI ∩ the acquisition footprint),
so the class areas add up to the polygon's own area: a partition, checked against a declared
tolerance before anything is published. Pure numpy: rasterio work lives in ops.py.

Precedence (first that applies wins, for the part of a pixel inside the footprint):
  nodata › obscured › invalid for the method › unknown › valid.
The part of a pixel outside the footprint is "outside footprint", whatever the file holds there.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from bso_domain import quality
from numpy.typing import NDArray

from bso_worker.ndvi_method import Calibration, reflectance

# Raster codes; 0 is "not in the area" (the raster's nodata), never a class.
CLASSES: dict[int, str] = {1: "outside_footprint", 2: "nodata", 3: "obscured", 4: "invalid_for_method",
                           5: "unknown", 6: "valid"}
CODE = {name: code for code, name in CLASSES.items()}
SCL_UNAVAILABLE = 255  # outside the SCL raster: no quality information at all

POLICIES: dict[str, dict[str, Any]] = {
    "s2-l2a-missingness/1": {
        "id": "s2-l2a-missingness/1",
        "for_method": "s2-l2a-ndvi-scl-strict/1",
        "precedence": ["outside_footprint", "nodata", "obscured", "invalid_for_method", "unknown", "valid"],
        "definitions": {
            "outside_footprint": "AOI area outside the acquisition footprint: this observation did not look there",
            "nodata": "inside the footprint, but red or NIR carries the declared nodata value",
            "obscured": "scene classification: cloud shadow (3), cloud medium/high probability (8, 9) or thin cirrus (10)",
            "invalid_for_method": "observed and not obscured, but unusable for NDVI: saturated or defective (SCL 1), "
                                  "negative reflectance, or a zero denominator",
            "unknown": "bands hold data but the scene classification is missing (SCL 0 or outside the SCL raster), "
                       "so usability cannot be judged",
            "valid": "usable for the NDVI method under this policy",
        },
        "scl_obscured": list(quality.S2_SCL_OBSCURED),
        "scl_invalid": list(quality.S2_SCL_INVALID),
        "scl_unknown": [*quality.S2_SCL_UNKNOWN, SCL_UNAVAILABLE],
        "area_weights": "fractional: share of each 10 m pixel inside the AOI polygon (and footprint), "
                        "by 10 x 10 subsampling",
        "subsample": 10,
        "closure_tolerance": 0.005,  # relative: |sum of classes - polygon area| / polygon area
        "validation": "NOT_VALIDATED",
        "limits": "Says where this observation is usable for one method. It does not detect every blind spot: "
                  "not sub-pixel features, not what the method cannot measure, not what no one recorded.",
    },
}


def coverage_fraction(sub_inside: NDArray[np.bool_], k: int) -> NDArray[np.float64]:
    """Share of each pixel inside a shape, from a mask rasterized on a k-times finer grid."""
    h, w = sub_inside.shape[0] // k, sub_inside.shape[1] // k
    if (h * k, w * k) != sub_inside.shape:
        raise ValueError("subsampled mask is not a whole multiple of the grid")
    return sub_inside.reshape(h, k, w, k).mean(axis=(1, 3))


def classify(nir_dn: NDArray[Any], red_dn: NDArray[Any], scl: NDArray[Any], nir_cal: Calibration,
             red_cal: Calibration, policy: dict[str, Any]) -> NDArray[np.uint8]:
    """The class of what the file holds at each pixel (codes 2..6), by the policy's precedence."""
    if not (nir_dn.shape == red_dn.shape == scl.shape):
        raise ValueError("bands and SCL are not on one grid")
    nir, red = reflectance(nir_dn, nir_cal), reflectance(red_dn, red_cal)
    nodata = (nir_dn == nir_cal.nodata) | (red_dn == red_cal.nodata)
    obscured = np.isin(scl, policy["scl_obscured"])
    invalid = np.isin(scl, policy["scl_invalid"]) | (nir < 0) | (red < 0) | (nir + red == 0)
    unknown = np.isin(scl, policy["scl_unknown"])
    out = np.full(nir_dn.shape, CODE["valid"], dtype=np.uint8)
    # Lowest precedence first, so each later assignment overrides: the first rule that applies wins.
    for name, mask in (("unknown", unknown), ("invalid_for_method", invalid), ("obscured", obscured),
                       ("nodata", nodata)):
        out[mask] = CODE[name]
    return out


def assess(aoi_frac: NDArray[np.float64], aoi_fp_frac: NDArray[np.float64], cls: NDArray[np.uint8],
           pixel_area_m2: float, aoi_area_m2: float, policy: dict[str, Any]) -> tuple[dict[str, Any], NDArray[np.uint8]]:
    """Class areas (m²) over the AOI, the closure check, and a display raster (one code per pixel:
    the class holding most of the pixel's AOI share; 0 outside the AOI).

    Raises ValueError if the partition does not close within the policy's tolerance."""
    if not (aoi_frac.shape == aoi_fp_frac.shape == cls.shape):
        raise ValueError("weights and classes are not on one grid")
    if np.any(aoi_fp_frac > aoi_frac + 1e-12):
        raise ValueError("AOI ∩ footprint exceeds the AOI")
    areas = {name: 0.0 for name in CLASSES.values()}
    areas["outside_footprint"] = float((aoi_frac - aoi_fp_frac).sum()) * pixel_area_m2
    for code, name in CLASSES.items():
        if name != "outside_footprint":
            areas[name] = float(aoi_fp_frac[cls == code].sum()) * pixel_area_m2
    total = sum(areas.values())
    closure = abs(total - aoi_area_m2) / aoi_area_m2 if aoi_area_m2 > 0 else float("inf")
    if closure > policy["closure_tolerance"]:
        raise ValueError(f"class areas sum to {total:.1f} m², the AOI is {aoi_area_m2:.1f} m² "
                         f"(closure error {closure:.4%} > {policy['closure_tolerance']:.2%})")
    display = np.where(aoi_fp_frac * 2 >= aoi_frac, cls, CODE["outside_footprint"]).astype(np.uint8)
    display[aoi_frac <= 0] = 0
    record = {
        "policy": policy["id"], "denominator": "AOI polygon area (m²), planar in the grid's projection",
        "aoi_area_m2": aoi_area_m2, "class_area_m2": areas,
        "class_share": {k: v / aoi_area_m2 for k, v in areas.items()} if aoi_area_m2 > 0 else None,
        "closure": {"sum_m2": total, "relative_error": closure, "tolerance": policy["closure_tolerance"]},
        "display_rule": "each pixel shows the class holding most of its AOI share; areas use exact shares",
    }
    return record, display

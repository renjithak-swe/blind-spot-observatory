"""sentinel2_ndvi 2.0.0 method (M05): calibration from the source's declared representation,
validity masks and area statistics, as pure functions over arrays (golden-tested).

Calibration: reflectance = DN * scale + offset, applied exactly once, with scale, offset and
nodata taken from the asset's declared `raster:bands`. The processing baseline does not
calibrate; it only checks the declaration:
- baseline >= 04.00 with offset -0.1: raw DN, which carry the BOA_ADD_OFFSET;
- baseline >= 04.00 with offset 0: pre-adjusted DN (the provider removed the offset);
- baseline < 04.00 with offset 0: raw DN from before the offset existed;
- anything else is a conflict, and the run fails instead of picking one.
A missing declaration blocks the run (T04): it never falls back to an assumed rule.

Unvalidated method: the outputs are computed products with scientific_validation NOT_ASSESSED
until a scientific reviewer validates this profile (release condition, M05 DoD).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from bso_worker.errors import OperationError

# Scene Classification Layer classes (Sen2Cor). The strict profile treats these as invalid for
# NDVI; it is a scientific choice, versioned with the profile, pending reviewer validation.
SCL_CLASSES = {0: "no_data", 1: "saturated_or_defective", 2: "dark_area", 3: "cloud_shadow", 4: "vegetation",
               5: "not_vegetated", 6: "water", 7: "unclassified", 8: "cloud_medium_probability",
               9: "cloud_high_probability", 10: "thin_cirrus", 11: "snow_ice"}
METHOD_PROFILES: dict[str, dict[str, Any]] = {
    "strict": {"id": "s2-l2a-ndvi-scl-strict/1", "scl_invalid": [0, 1, 3, 8, 9, 10],
               "negative_reflectance": "invalid", "aoi_pixel_rule": "pixel centre inside the AOI polygon",
               "scl_resampling": "nearest", "validation": "NOT_VALIDATED"},
}
_S2_SCALE = 1e-4


@dataclass(frozen=True)
class Calibration:
    scale: float
    offset: float
    nodata: float
    representation: str  # "raw" or "pre_adjusted"

    def as_dict(self) -> dict[str, Any]:
        return {"scale": self.scale, "offset": self.offset, "nodata": self.nodata,
                "representation": self.representation, "applied": "reflectance = DN * scale + offset, once"}


def calibration(declared: dict[str, Any] | None, baseline: str | None, band: str) -> Calibration:
    d = declared or {}
    missing = [f for f in ("scale", "offset", "nodata") if d.get(f) is None]
    if baseline is None:
        missing.append("processing baseline")
    if missing:
        raise OperationError("METADATA_MISSING", f"{band}: the source does not declare {', '.join(missing)}",
                             retryable=False)
    scale, offset = float(d["scale"]), float(d["offset"])
    if not math.isclose(scale, _S2_SCALE, rel_tol=1e-9):
        raise OperationError("CALIBRATION_CONFLICT", f"{band}: scale {scale} is not Sentinel-2 L2A reflectance "
                             f"({_S2_SCALE})", retryable=False)
    new_baseline = float(str(baseline)) >= 4.0
    if math.isclose(offset, 0.0, abs_tol=1e-12):
        representation = "pre_adjusted" if new_baseline else "raw"
    elif new_baseline and math.isclose(offset, -0.1, rel_tol=1e-9):
        representation = "raw"
    else:
        raise OperationError("CALIBRATION_CONFLICT", f"{band}: offset {offset} does not fit processing baseline "
                             f"{baseline}", retryable=False)
    return Calibration(scale, offset, float(d["nodata"]), representation)


def reflectance(dn: NDArray[Any], cal: Calibration) -> NDArray[np.float64]:
    return dn.astype(np.float64) * cal.scale + cal.offset


def ndvi_with_masks(nir_dn: NDArray[Any], red_dn: NDArray[Any], nir_cal: Calibration, red_cal: Calibration,
                    inside: NDArray[np.bool_], scl: NDArray[Any], profile: dict[str, Any],
                    flagged: NDArray[np.bool_] | None = None) -> tuple[NDArray[np.float32], dict[str, NDArray[np.bool_]]]:
    """NDVI (NaN where invalid) and each exclusion reason as a mask over the AOI pixels. Reasons
    overlap; `valid` is the common validity mask: inside the AOI and no reason applies."""
    if not (nir_dn.shape == red_dn.shape == inside.shape == scl.shape):
        raise OperationError("INPUT_GRID_MISMATCH", "bands, SCL and AOI mask are not on one grid", retryable=False)
    nir, red = reflectance(nir_dn, nir_cal), reflectance(red_dn, red_cal)
    denom = nir + red
    reasons = {
        "nodata": inside & ((nir_dn == nir_cal.nodata) | (red_dn == red_cal.nodata)),
        # `flagged` is another sensor's quality mask (Landsat QA bits) in place of Sentinel-2 SCL classes.
        **({"scl_invalid": inside & np.isin(scl, profile["scl_invalid"])} if flagged is None else {"qa_flagged": flagged}),
        "negative_reflectance": inside & ((nir < 0) | (red < 0)),
        "zero_denominator": inside & (denom == 0),
    }
    valid = inside.copy()
    for mask in reasons.values():
        valid &= ~mask
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = np.where(valid, (nir - red) / denom, np.nan).astype(np.float32)
    return ndvi, {**reasons, "valid": valid}


def statistics(ndvi: NDArray[np.float32], masks: dict[str, NDArray[np.bool_]], inside: NDArray[np.bool_],
               scl: NDArray[Any], pixel_area_m2: float, aoi_area_m2: float) -> dict[str, Any]:
    """Area statistics over the AOI polygon. Weights are pixel areas in square metres (UTM grid, so
    every pixel has the same area), never a scene-level percentage. Usable coverage is the valid
    area over the AOI polygon's own area; unknown is not zero (invariant 1)."""
    valid = masks["valid"]
    values = ndvi[valid].astype(np.float64)
    weights = np.full(values.shape, pixel_area_m2)
    in_aoi = scl[inside]
    stats: dict[str, Any] = {
        "aoi_area_m2": aoi_area_m2,
        "aoi_pixel_area_m2": float(inside.sum()) * pixel_area_m2,
        "valid_area_m2": float(valid.sum()) * pixel_area_m2,
        "usable_coverage": float(valid.sum()) * pixel_area_m2 / aoi_area_m2 if aoi_area_m2 > 0 else None,
        "excluded_area_m2": {k: float(m.sum()) * pixel_area_m2 for k, m in masks.items() if k != "valid"},
        "scl_area_m2_in_aoi": {SCL_CLASSES.get(int(c), f"class_{int(c)}"): float(n) * pixel_area_m2
                               for c, n in zip(*np.unique(in_aoi, return_counts=True), strict=True)},
        "ndvi": None,
    }
    if values.size:
        stats["ndvi"] = {"mean_area_weighted": float(np.average(values, weights=weights)),
                         "min": float(values.min()), "max": float(values.max()),
                         "p10": float(np.percentile(values, 10)), "p50": float(np.percentile(values, 50)),
                         "p90": float(np.percentile(values, 90))}
    return stats


def difference_statistics(earlier: NDArray[Any], later: NDArray[Any], inside: NDArray[np.bool_],
                          pixel_area_m2: float) -> tuple[NDArray[np.float32], dict[str, Any]]:
    """later − earlier over the common validity mask inside the AOI; pixels missing in either are
    NaN and counted by which side lacked them (missing is not unchanged: invariant 1). Pixels
    outside the AOI polygon are not "missing" and are not counted."""
    ok_a, ok_b = np.isfinite(earlier) & inside, np.isfinite(later) & inside
    both = ok_a & ok_b
    diff = np.where(both, later.astype(np.float64) - earlier.astype(np.float64), np.nan).astype(np.float32)
    values = diff[both].astype(np.float64)
    stats: dict[str, Any] = {
        "common_valid_area_m2": float(both.sum()) * pixel_area_m2,
        "missing_area_m2": {"in_earlier_only": float((~ok_a & ok_b).sum()) * pixel_area_m2,
                            "in_later_only": float((ok_a & ~ok_b).sum()) * pixel_area_m2,
                            "in_both": float((inside & ~ok_a & ~ok_b).sum()) * pixel_area_m2},
        "difference": None,
    }
    if values.size:
        stats["difference"] = {"mean_area_weighted": float(np.average(values, weights=np.full(values.shape, pixel_area_m2))),
                               "p10": float(np.percentile(values, 10)), "p50": float(np.percentile(values, 50)),
                               "p90": float(np.percentile(values, 90))}
    return diff, stats

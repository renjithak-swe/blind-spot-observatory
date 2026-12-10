"""Measurement compatibility (M05, T05): the one rule deciding whether two evidence versions may
be compared numerically. Visual side-by-side comparison is always available, each layer with its
own legend; a numeric difference needs the same measured quantity, method and grid. Nothing is
reprojected or resampled to make inputs fit (cross-zone or unvalidated harmonisation stays
unavailable: M05 release condition)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Operations whose output is a quantity, with the property it measures. Only these can be
# subtracted, and only from the same property.
QUANTITIES: dict[tuple[str, str], str] = {
    ("sentinel2_ndvi", "2.0.0"): "NDVI from Sentinel-2 L2A surface reflectance",
    ("landsat_ndvi", "1.0.0"): "NDVI from Landsat 8/9 Collection 2 Level-2 surface reflectance",
}
VISUAL = {"allowed": True, "how": "side by side, each layer with its own legend; no shared scale is implied"}


@dataclass(frozen=True)
class ProductFacts:
    version_id: str
    evidence_kind: str
    operation: tuple[str, str] | None = None
    profile: str | None = None
    crs: str | None = None
    transform: tuple[float, ...] | None = None
    shape: tuple[int, int] | None = None
    aoi_version_id: str | None = None
    acquired_at: str | None = None        # the source acquisition the product was computed from
    acquisition_key: str | None = None


def evaluate(a: ProductFacts, b: ProductFacts) -> dict[str, Any]:
    reasons: list[str] = []
    if a.version_id == b.version_id:
        reasons.append("the same evidence version twice")
    for f in (a, b):
        if f.evidence_kind != "DERIVED_PRODUCT" or f.operation is None:
            reasons.append(f"{f.version_id} is a {f.evidence_kind.lower().replace('_', ' ')}, not a computed "
                           "quantity: compute a product from it first")
        elif f.operation not in QUANTITIES:
            reasons.append(f"{f.version_id} ({f.operation[0]} {f.operation[1]}) is not a registered quantitative product")
    if not reasons:
        qa, qb = QUANTITIES[a.operation], QUANTITIES[b.operation]  # type: ignore[index]
        if qa != qb:
            reasons.append(f"different observable properties: {qa} vs {qb}")
        if (a.operation, a.profile) != (b.operation, b.profile):
            reasons.append("different method versions or profiles")
        if a.crs != b.crs:
            reasons.append(f"different coordinate reference systems ({a.crs} vs {b.crs}); reprojection is not available")
        elif (a.transform, a.shape) != (b.transform, b.shape):
            reasons.append("different grids; resampling is not available")
        if a.aoi_version_id != b.aoi_version_id:
            reasons.append("computed over different area versions")
        if a.acquired_at is None or b.acquired_at is None:
            reasons.append("the acquisition time of a product's source is unknown, so earlier and later cannot be told")
        elif a.acquired_at == b.acquired_at or (a.acquisition_key and a.acquisition_key == b.acquisition_key):
            reasons.append("both products come from the same acquisition")
    return {"quantitative": {"allowed": not reasons, "reasons": reasons}, "visual": VISUAL}


async def load_facts(db: AsyncSession, version_id: str) -> ProductFacts:
    row = (await db.execute(text("""
        SELECT e.evidence_kind::text AS kind, pm.manifest_content AS m,
               (SELECT a.acquisition_start::text FROM bso.derived_from_link d
                  JOIN bso.evidence_version sv ON sv.id = d.source_evidence_version_id
                  JOIN bso.acquisition a ON a.id = sv.acquisition_id
                 WHERE d.derived_evidence_version_id = v.id LIMIT 1) AS acquired_at,
               (SELECT a.identity_key FROM bso.derived_from_link d
                  JOIN bso.evidence_version sv ON sv.id = d.source_evidence_version_id
                  JOIN bso.acquisition a ON a.id = sv.acquisition_id
                 WHERE d.derived_evidence_version_id = v.id LIMIT 1) AS acquisition_key
        FROM bso.evidence_version v
        JOIN bso.evidence e ON e.id = v.evidence_id
        LEFT JOIN bso.derived_product dp ON dp.evidence_version_id = v.id
        LEFT JOIN bso.processing_manifest pm ON pm.id = dp.processing_manifest_id
        WHERE v.id = CAST(:id AS uuid)
    """), {"id": version_id})).one()
    m: dict[str, Any] | None = row.m
    if not m:
        return ProductFacts(version_id, row.kind)
    method = m.get("method") or {}
    grid = method.get("grid") or {}
    shape = m.get("output", {}).get("shape")
    return ProductFacts(
        version_id, row.kind, (m["operation"]["name"], m["operation"]["version"]),
        (method.get("profile") or {}).get("id"), m.get("output", {}).get("crs"),
        tuple(grid["transform"]) if grid.get("transform") else None,
        (int(shape[0]), int(shape[1])) if shape else None, m.get("aoi_version_id"), row.acquired_at, row.acquisition_key)

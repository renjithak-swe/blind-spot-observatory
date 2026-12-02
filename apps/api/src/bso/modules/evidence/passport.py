"""Sensor Passport — read model assembled from stored records.

Never makes external network calls. All inputs come from the database (snapshot
metadata, acquisition, evidence_version).

Band metadata extraction strategy:
  1. Per-asset `eo:bands` array (Earth Search, standard EO extension)
  2. Per-asset `gsd` for native grid spacing (REPORTED)
  3. Fall back to item-level `properties.gsd` (REPORTED, not per-band)
  4. Absent → UNKNOWN
"""

from __future__ import annotations

from typing import Any


def _mf(value: Any, status: str, source: str = "REPORTED") -> dict[str, Any]:
    return {"value": value, "status": status, "source": source}


def _extract_bands(item_dict: dict[str, Any]) -> list[dict[str, Any]]:
    """Return one passport band entry per asset that declares EO band metadata.

    For providers without per-asset eo:bands (e.g. Copernicus), returns a minimal
    entry per asset keyed by asset_key with gsd from item-level properties.
    """
    assets: dict[str, Any] = item_dict.get("assets", {})
    props: dict[str, Any] = item_dict.get("properties", {})
    item_gsd = props.get("gsd")

    result: list[dict[str, Any]] = []

    for asset_key, asset in assets.items():
        eo_bands: list[dict[str, Any]] = asset.get("eo:bands", [])
        asset_gsd = asset.get("gsd")

        if eo_bands:
            for band in eo_bands:
                gsd_val = asset_gsd if asset_gsd is not None else item_gsd
                result.append({
                    "assetKey": asset_key,
                    "bandName": _mf(band.get("name"), "REPORTED" if band.get("name") else "UNKNOWN"),
                    "commonName": _mf(band.get("common_name"), "REPORTED" if band.get("common_name") else "UNKNOWN"),
                    "centerWavelengthMicrometres": _mf(
                        band.get("center_wavelength"),
                        "REPORTED" if band.get("center_wavelength") is not None else "UNKNOWN",
                    ),
                    "nativeGridSpacingMetres": _mf(
                        gsd_val,
                        "REPORTED" if gsd_val is not None else "UNKNOWN",
                    ),
                    # shortcut: effective resolution is never computed here; E04+ derives it
                    "effectiveResolutionMetres": _mf(None, "UNKNOWN"),
                })
        elif asset.get("type", "").startswith("image/"):
            # Image asset without eo:bands: record minimal entry with available gsd
            gsd_val = asset_gsd if asset_gsd is not None else item_gsd
            result.append({
                "assetKey": asset_key,
                "bandName": _mf(None, "UNKNOWN"),
                "commonName": _mf(None, "UNKNOWN"),
                "centerWavelengthMicrometres": _mf(None, "UNKNOWN"),
                "nativeGridSpacingMetres": _mf(
                    gsd_val,
                    "REPORTED" if gsd_val is not None else "UNKNOWN",
                ),
                "effectiveResolutionMetres": _mf(None, "UNKNOWN"),
            })

    return result


def build_passport(
    *,
    version_id: str,
    evidence_id: str,
    version_number: int,
    platform: str | None,
    instrument: str | None,
    acquisition_start: str | None,
    footprint: Any,
    source_properties: dict[str, Any],
    snapshot_id: str,
    snapshot_checksum: str | None,
    retrieved_at: str,
    item_dict: dict[str, Any],
) -> dict[str, Any]:
    """Assemble the Sensor Passport response dict from stored fields."""
    props = item_dict.get("properties", {})
    stac_extensions = item_dict.get("stac_extensions", [])

    platform_val = platform or props.get("platform")
    instrument_val = instrument or props.get("instruments")
    cloud_cover = props.get("eo:cloud_cover")

    return {
        "evidenceVersionId": version_id,
        "evidenceId": evidence_id,
        "versionNumber": version_number,
        "acquisition": {
            "platform": _mf(platform_val, "REPORTED" if platform_val else "UNKNOWN"),
            "instrument": _mf(instrument_val, "REPORTED" if instrument_val else "UNKNOWN"),
            "acquisitionDatetime": _mf(
                acquisition_start,
                "REPORTED" if acquisition_start else "UNKNOWN",
            ),
        },
        "quality": {
            "sceneCloudCoverPercent": _mf(
                cloud_cover,
                "REPORTED" if cloud_cover is not None else "UNKNOWN",
            ),
        },
        "bands": _extract_bands(item_dict),
        "stacExtensions": stac_extensions,
        "provenance": {
            "snapshotId": snapshot_id,
            "snapshotChecksum": snapshot_checksum,
            "retrievedAt": retrieved_at,
        },
    }

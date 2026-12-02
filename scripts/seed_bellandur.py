"""Seed a multi-perspective Bellandur Lake investigation for demonstration.

All data is [SYNTHETIC DEMONSTRATION DATA] — clearly labelled, scientifically
plausible but not validated against real observations.

Idempotent: re-running skips creation if the slug already exists and prints
the existing investigation ID. Safe to run against a live dev API.

Usage:
    python scripts/seed_bellandur.py
    python scripts/seed_bellandur.py --api http://localhost:8000
    python scripts/seed_bellandur.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse as _parse
from typing import Any

# Windows consoles default to cp1252; force UTF-8 so em-dashes and other
# Unicode in content strings print without UnicodeEncodeError.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    import urllib.request as _req
    import urllib.error as _err
except ImportError:
    sys.exit("Python 3.x required")

SLUG = "bellandur-multipersp-demo"
API = "http://localhost:8000"

_bearer_token: str | None = None


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def acquire_token(api: str, username: str, password: str) -> str:
    data = _parse.urlencode({"username": username, "password": password}).encode()
    req = _req.Request(
        f"{api}/api/v1/auth/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with _req.urlopen(req) as resp:
        return json.loads(resp.read())["access_token"]


def post(url: str, body: dict, dry_run: bool = False) -> dict:
    if dry_run:
        print(f"  [dry-run] POST {url}")
        print(f"           {json.dumps(body, indent=2)[:200]}")
        return {"_dry_run": True}
    data = json.dumps(body).encode()
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if _bearer_token:
        headers["Authorization"] = f"Bearer {_bearer_token}"
    req = _req.Request(url, data=data, headers=headers, method="POST")
    try:
        with _req.urlopen(req) as resp:
            return json.loads(resp.read())
    except _err.HTTPError as e:
        body_text = e.read().decode(errors="replace")
        print(f"  ERROR {e.code} on POST {url}: {body_text[:300]}", file=sys.stderr)
        raise


def get(url: str) -> dict | list:
    with _req.urlopen(url) as resp:
        return json.loads(resp.read())


# ---------------------------------------------------------------------------
# Step helpers — each is idempotent via the API
# ---------------------------------------------------------------------------

def find_investigation(api: str) -> str | None:
    items: list = get(f"{api}/api/v1/investigations")  # type: ignore[assignment]
    for inv in items:
        if inv["slug"] == SLUG:
            return inv["id"]
    return None


def seed(api: str, dry_run: bool, username: str = "steward", password: str = "steward123") -> None:
    global _bearer_token
    if not dry_run:
        print("Acquiring auth token…")
        _bearer_token = acquire_token(api, username, password)

    # ── 1. Investigation ────────────────────────────────────────────────────
    existing = find_investigation(api)
    if existing:
        print(f"Investigation already exists: {existing}  (slug={SLUG})")
        inv_id = existing
    else:
        print("Creating investigation…")
        r = post(f"{api}/api/v1/investigations", {
            "slug": SLUG,
            "title": "[SYNTHETIC] Bellandur Lake — Multi-Perspective Ecosystem Study",
            "questions": [
                "What is the spatial extent and seasonal variation of floating vegetation in Bellandur Lake, 2022–2024? [SYNTHETIC DEMONSTRATION DATA]",
                "How does monsoon cloud cover affect the reliability of optical vegetation indices for this site, and what complementary sensing methods could reduce this blind spot? [SYNTHETIC DEMONSTRATION DATA]",
            ],
        }, dry_run)
        inv_id = r.get("investigation_id", "dry-run-id")
        print(f"  -> investigation_id={inv_id}")

    if dry_run:
        print("\nDry-run complete — no data written.")
        return

    # ── 2. Limitations ──────────────────────────────────────────────────────
    print("Creating limitations…")

    lim1 = post(f"{api}/api/v1/limitations", {
        "investigation_id": inv_id,
        "limitation_type": "Sentinel-2 optical gap — monsoon season cloud cover",
        "category": "OBSERVATION_AVAILABILITY",
        "description": (
            "[SYNTHETIC] Dense cloud cover during June–September monsoon season prevents "
            "reliable Sentinel-2 optical observations. Scene-level cloud fraction typically "
            "exceeds 80%. This period coincides with peak seasonal variability in lake "
            "vegetation health, creating a structurally unobservable window. "
            "Non-detection of vegetation change during this period must not be interpreted "
            "as absence of change."
        ),
        "detectability_assessment": "Not detectable via passive optical sensing during monsoon. SAR (C-band) observations are unaffected by cloud cover.",
        "assessment_method": "Visual inspection of Sentinel-2 scene-level cloud fraction metadata for 2022–2024 acquisition archive.",
    })
    lim1_id = lim1["limitation_id"]
    print(f"  -> limitation 1 (cloud cover): {lim1_id}")

    lim2 = post(f"{api}/api/v1/limitations", {
        "investigation_id": inv_id,
        "limitation_type": "10 m spatial resolution — sub-pixel heterogeneity undetectable",
        "category": "DETECTION_CAPABILITY",
        "description": (
            "[SYNTHETIC] Sentinel-2 10 m ground sampling distance cannot resolve heterogeneous "
            "vegetation patches smaller than ~10 m. Mixed pixels at the water–vegetation boundary "
            "produce intermediate NDVI values that do not cleanly classify as either open water "
            "or floating vegetation. The proportion of mixed pixels along the perimeter is "
            "estimated at 15–30% of the total detected area. This is a structural limit of "
            "the sensor, not a processing artefact."
        ),
        "detectability_assessment": "Partially detectable via spectral unmixing or higher-resolution sensors (e.g. PlanetScope at 3 m).",
        "assessment_method": "Comparison of Sentinel-2 classified extent against 3 m reference imagery for one dry-season acquisition.",
    })
    lim2_id = lim2["limitation_id"]
    print(f"  -> limitation 2 (spatial resolution): {lim2_id}")

    # ── 3. Annotations ──────────────────────────────────────────────────────
    print("Creating annotations…")

    ann1 = post(f"{api}/api/v1/investigations/{inv_id}/annotations", {
        "annotation_type": "SPATIAL",
        "epistemic_class": "EMPIRICAL",
        "description": (
            "[SYNTHETIC] Approximate boundary of Bellandur Lake main water body and fringing "
            "vegetation zone as digitised from Sentinel-2 true-colour composite (dry season, "
            "February 2023). Includes open water and persistent floating vegetation. "
            "Area ~3.6 km². Coordinate system: WGS84."
        ),
        "geometry_geojson": {
            "type": "Polygon",
            "coordinates": [[
                [77.635, 12.908], [77.665, 12.908],
                [77.665, 12.925], [77.635, 12.925],
                [77.635, 12.908],
            ]],
        },
    })
    print(f"  → annotation 1 (spatial extent): {ann1['annotation_id']}")

    ann2 = post(f"{api}/api/v1/investigations/{inv_id}/annotations", {
        "annotation_type": "TEMPORAL",
        "epistemic_class": "EMPIRICAL",
        "description": (
            "[SYNTHETIC] June–September monsoon window: structurally unobservable by Sentinel-2 "
            "optical sensors due to persistent cloud cover. Any vegetation index values "
            "derived from optical data during this window should be treated as unreliable. "
            "Radar (SAR) observations remain valid throughout."
        ),
        "temporal_start": "2023-06-01T00:00:00Z",
        "temporal_end": "2023-09-30T00:00:00Z",
    })
    print(f"  → annotation 2 (temporal blind spot): {ann2['annotation_id']}")

    # ── 4. Claims ────────────────────────────────────────────────────────────
    print("Creating claims…")

    claim1 = post(f"{api}/api/v1/investigations/{inv_id}/claims", {
        "statement": (
            "[SYNTHETIC] Floating vegetation extent in Bellandur Lake increased by an estimated "
            "12–18% between 2022 and 2024 dry-season periods, based on Sentinel-2 NDVI "
            "analysis of February acquisitions. This estimate excludes the monsoon period "
            "where no reliable optical data is available. "
            "Uncertainty: NDVI threshold sensitivity ±0.05 produces ±5% extent variation. "
            "Excludes monsoon-season dynamics — the full annual cycle is structurally "
            "unobservable via optical sensing."
        ),
        "epistemic_class": "INFERRED",
        "scope_description": (
            "Dry-season periods only (January–April). Two Sentinel-2 Level-2A acquisitions: "
            "February 2022 and February 2024. NDVI threshold 0.3 for floating vegetation class."
        ),
    })
    claim1_id = claim1["claim_id"]
    print(f"  → claim 1 (vegetation increase): {claim1_id}")

    claim2 = post(f"{api}/api/v1/investigations/{inv_id}/claims", {
        "statement": (
            "[SYNTHETIC] The water quality degradation visible at the lake surface is primarily "
            "associated with the dense macrophyte mat rather than open-water algal blooms. "
            "This interpretation integrates satellite-derived NDVI with community reports of "
            "odour and reduced dissolved oxygen. It is a situated interpretation and must not "
            "be treated as a universal conclusion from remote sensing alone. Alternative "
            "explanations (algal bloom, effluent discharge patterns) have not been ruled out."
        ),
        "epistemic_class": "SITUATED",
        "scope_description": (
            "Ground-truth surveys from community monitoring groups, 2022–2023. "
            "Causal link between macrophyte density and water quality parameters is not "
            "independently validated by in-situ measurement in this dataset."
        ),
    })
    claim2_id = claim2["claim_id"]
    print(f"  → claim 2 (water quality, situated): {claim2_id}")

    # ── 5. Contributions ─────────────────────────────────────────────────────
    print("Creating contributions…")

    contrib1 = post(f"{api}/api/v1/contributions", {
        "investigation_id": inv_id,
        "contribution_type": "CHALLENGE",
        "epistemic_class": "INFERRED",
        "content": {
            "challenge_target": "claim — vegetation increase estimate",
            "challenge_text": (
                "[SYNTHETIC] The 12–18% increase estimate uses a fixed NDVI threshold of 0.3 "
                "applied uniformly across both years. Sentinel-2 Level-2A atmospheric correction "
                "quality varies between acquisitions. A 5% change in surface reflectance due to "
                "atmospheric artefacts would produce an apparent NDVI shift of approximately 0.02, "
                "which is within the range that changes the classification of mixed-pixel boundary "
                "zones. The estimate should be reported with an explicit atmospheric correction "
                "uncertainty band, not a single-value range."
            ),
            "suggested_resolution": "Report NDVI-based extent as a range conditioned on atmospheric correction confidence level. Apply relative calibration between the two acquisition dates.",
        },
        "consent": {
            "permitted_purposes": ["research", "demonstration"],
            "permitted_audiences": ["public"],
            "redistribution_allowed": True,
            "derivative_use_allowed": True,
            "ai_processing_allowed": False,
            "consent_text_version": "v1",
        },
    })
    contrib1_id = contrib1["contribution_id"]
    print(f"  → contribution 1 (CHALLENGE on claim 1): {contrib1_id}")

    contrib2 = post(f"{api}/api/v1/contributions", {
        "investigation_id": inv_id,
        "contribution_type": "NARRATIVE",
        "epistemic_class": "SITUATED",
        "content": {
            "narrator_context": "Resident of Bellandur ward, observation period 2019–2024",
            "narrative": (
                "[SYNTHETIC] The lake used to smell only during the dry summer months when the "
                "water level dropped. Since 2021, the smell is present year-round, including "
                "during and after monsoon rains. The green surface mat now persists even after "
                "heavy rain events that used to flush the lake. Local fishing activity stopped "
                "in 2022 when the net catches dropped to near zero. This change is not captured "
                "by satellite data, which shows the lake as 'green' throughout — but that "
                "greenness was not always there, and the lake did not always smell."
            ),
            "observation_method": "Direct observation, long-term residence in the catchment area",
        },
        "consent": {
            "permitted_purposes": ["research", "demonstration"],
            "permitted_audiences": ["research_community"],
            "redistribution_allowed": False,
            "derivative_use_allowed": False,
            "ai_processing_allowed": False,
            "attribution_policy": "Contributor identified only as 'local resident, Bellandur ward'",
            "consent_text_version": "v1",
        },
    })
    contrib2_id = contrib2["contribution_id"]
    print(f"  → contribution 2 (NARRATIVE, situated): {contrib2_id}")

    # ── 6. Proposals ─────────────────────────────────────────────────────────
    print("Creating proposals…")

    prop1 = post(f"{api}/api/v1/proposals", {
        "investigation_id": inv_id,
        "question": (
            "[SYNTHETIC] Can Sentinel-1 SAR C-band backscatter observations provide a "
            "complementary record of floating vegetation extent during the June–September "
            "monsoon window that is structurally unobservable by optical sensors?"
        ),
        "target_variables": {
            "primary": "floating vegetation extent (m²)",
            "secondary": "surface roughness index (SAR backscatter σ⁰)",
        },
        "proposed_method": {
            "type": "REMOTE_SENSING",
            "description": (
                "Acquire Sentinel-1 GRD IW mode VV+VH polarisation imagery over Bellandur Lake "
                "at 10 m resolution for June–September 2023 and 2024. Apply dual-polarisation "
                "decomposition to separate open water (low backscatter) from floating vegetation "
                "(higher cross-pol backscatter). Validate against available cloud-free optical "
                "acquisitions at the margins of the monsoon window."
            ),
            "is_exploratory": False,
        },
        "originating_limitation_id": lim1_id,
        "proposed_frequency": "12-day revisit (Sentinel-1 repeat cycle)",
        "proposed_duration": "2 monsoon seasons (June–September 2023, 2024)",
        "equipment_or_source": "ESA Copernicus Sentinel-1 (free and open access via CDSE)",
    })
    print(f"  → proposal 1 (SAR for monsoon gap): {prop1['proposal_id']}")

    prop2 = post(f"{api}/api/v1/proposals", {
        "investigation_id": inv_id,
        "question": (
            "[SYNTHETIC] Would a systematic community monitoring protocol at fixed observation "
            "points around the lake perimeter provide temporally continuous in-situ data to "
            "ground-truth satellite-derived vegetation extent estimates?"
        ),
        "target_variables": {
            "primary": "floating vegetation presence/absence at fixed transect points",
            "secondary": "odour severity, water surface colour (qualitative)",
        },
        "proposed_method": {
            "type": "COMMUNITY_OBSERVATION",
            "description": (
                "Establish 8 fixed observation points around the Bellandur Lake perimeter. "
                "Train community volunteers to record monthly: vegetation presence/absence "
                "within a defined 50 m radius, qualitative water surface description, "
                "and any unusual observations. Record GPS coordinates and date. Correlate "
                "with satellite acquisition dates to provide co-located ground truth."
            ),
            "is_exploratory": True,
        },
        "originating_limitation_id": lim2_id,
        "proposed_frequency": "Monthly minimum; fortnightly preferred",
        "proposed_duration": "12 months pilot",
        "equipment_or_source": "Community volunteers; smartphone GPS; structured paper/digital form",
    })
    print(f"  → proposal 2 (community monitoring): {prop2['proposal_id']}")

    # ── Summary ──────────────────────────────────────────────────────────────
    print()
    print("=" * 60)
    print("Seed complete.")
    print(f"  Investigation : {inv_id}")
    print(f"  Slug          : {SLUG}")
    print(f"  Limitations   : 2  (cloud cover, spatial resolution)")
    print(f"  Annotations   : 2  (spatial extent, temporal blind spot)")
    print(f"  Claims        : 2  (vegetation increase INFERRED, water quality SITUATED)")
    print(f"  Contributions : 2  (CHALLENGE on claim 1, NARRATIVE situated)")
    print(f"  Proposals     : 2  (SAR monsoon gap, community monitoring)")
    print()
    print("All data is [SYNTHETIC DEMONSTRATION DATA].")
    print(f"Open in browser: http://localhost:5173/investigations/{inv_id}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--api", default=API, help="API base URL (default: %(default)s)")
    p.add_argument("--dry-run", action="store_true", help="Print actions without writing")
    p.add_argument("--username", default="steward", help="Steward username for auth token")
    p.add_argument("--password", default=os.environ.get("STEWARD_PASSWORD", "steward123"), help="Steward password for auth token")
    args = p.parse_args()
    seed(args.api, args.dry_run, args.username, args.password)

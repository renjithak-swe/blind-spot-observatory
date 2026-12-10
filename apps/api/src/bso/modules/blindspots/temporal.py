"""M06-S2 temporal availability: a deterministic reading of one catalogue search plus the scenes the
investigation registered and their missingness assessments. Pure: no I/O, no clock.

Six things are kept apart (batch §8): available acquisitions, unusable observations, missing
observation opportunities, an incomplete search, a provider failure, and the question's own periods.
A gap is never an absence: it is "longer than the nominal revisit", expected under the nominal
cadence and not confirmed. A truncated or failed search makes no gap claim at all (T02).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

# Per product family. NOT_VALIDATED: thresholds await expert review (open owner item, as for
# s2-l2a-missingness/1).
POLICIES: dict[str, dict[str, Any]] = {
    "sentinel-2-l2a": {
        "id": "s2-l2a-temporal/1",
        "status": "NOT_VALIDATED",
        "nominal_revisit_days": 5.0,
        "revisit_source": ("ESA Sentinel-2 mission: 5-day revisit at the equator with two satellites in "
                           "operation. The effective revisit varies with latitude, overlap of relative "
                           "orbits and which satellites are operating."),
        # Overpass times drift by minutes between passes: an interval counts as a gap only past
        # revisit + tolerance, so an on-cadence acquisition is never a gap.
        "gap_tolerance_days": 0.5,
        "unusable_valid_share_below": 0.01,
        "limits": [
            "A gap means no acquisition was returned for longer than the nominal revisit. It is expected "
            "under the nominal cadence, not a confirmed missed acquisition.",
            "Usability comes only from a missingness assessment of a registered scene. Scene cloud cover "
            "is not usable coverage of the area and is never used here.",
            "A scene without an assessment is 'not assessed', neither usable nor unusable.",
            "Only one provider's catalogue was searched. Another archive may hold acquisitions this one did not return.",
        ],
    },
    "sentinel-1-grd": {
        "id": "sentinel-1-grd-temporal/1",
        "status": "NOT_VALIDATED",
        "nominal_revisit_days": 12.0,
        "revisit_source": ("Copernicus Sentinel-1: one satellite repeats its track every 12 days. Two satellites and "
                           "overlapping tracks often give more, and the acquisition plan differs by region."),
        "gap_tolerance_days": 1.0,
        "unusable_valid_share_below": 0.01,
        "limits": [
            "A gap means no acquisition was returned for longer than the nominal revisit, not a confirmed missed acquisition.",
            "Radar sees through cloud, but not through terrain shadow, and it measures surface structure, not colour.",
            "Usability comes only from a missingness assessment of a registered scene.",
            "Only one provider's catalogue was searched. Another archive may hold acquisitions this one did not return.",
        ],
    },
    "landsat-c2-l2": {
        "id": "landsat-c2-l2-temporal/1",
        "status": "NOT_VALIDATED",
        "nominal_revisit_days": 8.0,
        "revisit_source": ("USGS Landsat 8 and 9: each satellite revisits in 16 days and the two orbits are offset by "
                           "8 days, so a place is nominally observed about every 8 days. Overlap between neighbouring "
                           "paths (more at high latitude) can give more, and a scene may be skipped or unusable."),
        "gap_tolerance_days": 1.0,
        "unusable_valid_share_below": 0.01,
        "limits": [
            "A gap means no acquisition was returned for longer than the nominal revisit. It is expected "
            "under the nominal cadence, not a confirmed missed acquisition.",
            "Landsat pixels are 30 m: a gap or an acquisition says nothing about features smaller than that.",
            "Usability comes only from a missingness assessment of a registered scene. Scene cloud cover "
            "is not usable coverage of the area and is never used here.",
            "Only one provider's catalogue was searched. Another archive may hold acquisitions this one did not return.",
        ],
    },
}


@dataclass(frozen=True)
class Seen:
    """One acquisition time with its identity key (None = identity unknown, T03)."""
    acquired_at: datetime
    key: str | None


@dataclass(frozen=True)
class Registered:
    version_id: str
    acquired_at: datetime
    key: str | None


@dataclass(frozen=True)
class Period:
    label: str
    start: datetime
    end: datetime


def assess(*, start: datetime, end: datetime, policy: dict[str, Any] | None,
           outcome: str, failure: dict[str, str] | None, items: list[Seen],
           registered: list[Registered], valid_share: dict[str, float | None],
           periods: list[Period]) -> dict[str, Any]:
    """`outcome`: complete | no_matches | truncated | provider_failure. `valid_share` maps an evidence
    version to the valid share of its latest missingness assessment on the current AOI."""
    search_complete = outcome in ("complete", "no_matches")
    threshold = policy["unusable_valid_share_below"] if policy else None

    # Group by acquisition key; unknown identity stays one row per item (never merged, never assumed distinct).
    groups: dict[str, dict[str, Any]] = {}

    def group(key: str | None, at: datetime, uid: str) -> dict[str, Any]:
        g = groups.setdefault(key or f"unknown:{uid}", {
            "acquisition_key": key, "acquired_at": at, "returned_by_search": False, "registered_versions": []})
        g["acquired_at"] = min(g["acquired_at"], at)
        return g

    for n, s in enumerate(items):
        group(s.key, s.acquired_at, f"item{n}")["returned_by_search"] = True
    for r in registered:
        if start <= r.acquired_at <= end:
            group(r.key, r.acquired_at, r.version_id)["registered_versions"].append(r.version_id)

    acquisitions = []
    for g in sorted(groups.values(), key=lambda g: g["acquired_at"]):
        shares = [v for v in (valid_share.get(vid) for vid in g["registered_versions"]) if v is not None]
        best = max(shares) if shares else None
        usability = ("not_assessed" if best is None or threshold is None
                     else "unusable" if best < threshold else "usable")
        acquisitions.append({**g, "acquired_at": g["acquired_at"].isoformat(), "valid_share": best, "usability": usability})

    def count(rows: list[dict[str, Any]]) -> dict[str, int]:
        return {"acquisitions": sum(1 for a in rows if a["acquisition_key"]),
                "unknown_identity": sum(1 for a in rows if not a["acquisition_key"]),
                "usable": sum(1 for a in rows if a["usability"] == "usable"),
                "unusable": sum(1 for a in rows if a["usability"] == "unusable"),
                "not_assessed": sum(1 for a in rows if a["usability"] == "not_assessed")}

    # Missing opportunities: intervals between consecutive acquisition times, window edges included.
    if not search_complete:
        gaps: dict[str, Any] = {"status": "not_assessed", "reason": (
            "provider failure: the search returned nothing to reason from" if outcome == "provider_failure"
            else "search incomplete: results were capped, so a gap could be a page not read. Narrow the window."),
            "gaps": []}
    elif policy is None:
        gaps = {"status": "not_assessed", "reason": "no nominal revisit is declared for this product family", "gaps": []}
    else:
        revisit = policy["nominal_revisit_days"]
        times = sorted({start, end, *(s.acquired_at for s in items),
                        *(r.acquired_at for r in registered if start <= r.acquired_at <= end)})
        found = []
        for a, b in zip(times, times[1:], strict=False):
            days = (b - a).total_seconds() / 86400
            if days > revisit + policy["gap_tolerance_days"]:
                found.append({"start": a.isoformat(), "end": b.isoformat(), "days": round(days, 2),
                              "label": f"longer than the nominal {revisit:g}-day revisit: expected under the "
                                       "nominal cadence, not confirmed"})
        gaps = {"status": "assessed", "reason": None, "nominal_revisit_days": revisit, "gaps": found}

    question_periods = []
    for p in periods:
        inside = [a for a in acquisitions if p.start <= datetime.fromisoformat(a["acquired_at"]) <= p.end]
        c = count(inside)
        status = ("observed_usable" if c["usable"] else
                  "acquired_not_confirmed_usable" if inside else
                  "not_observed" if search_complete else "unknown")
        question_periods.append({"label": p.label, "start": p.start.isoformat(), "end": p.end.isoformat(),
                                 "counts": c, "status": status})

    return {"policy": policy, "window": {"start": start.isoformat(), "end": end.isoformat()},
            "search": {"outcome": outcome, "complete": search_complete, "failure": failure},
            "counts": count(acquisitions), "acquisitions": acquisitions,
            "missing_opportunities": gaps, "question_periods": question_periods}

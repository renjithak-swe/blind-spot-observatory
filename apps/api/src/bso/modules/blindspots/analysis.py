"""What a set of scenes shows, cannot show, and what to try next: sentences built from computed numbers.

Fixed rules over the coverage shares, the product compatibility rule and the capability registry.
Every finding carries its rule and numbers. There is no score, and nothing here reads pixels.
"""

from __future__ import annotations

from datetime import date
from itertools import combinations
from typing import Any

import numpy as np

from bso.modules.capabilities.registry import load_registry
from bso.modules.processing.compatibility import ProductFacts, evaluate
from bso.modules.sceneview.router import S2_IDS

COLLECTIONS = {"sentinel2": "sentinel2_l2a_collection1", "landsat": "landsat_c2_l2", "sentinel1": "sentinel_1_grd"}
NAMES = {"sentinel2": "Sentinel-2", "landsat": "Landsat", "sentinel1": "Sentinel-1 radar"}
_PRODUCTS = {"sentinel2": (("sentinel2_ndvi", "2.0.0"), "s2-l2a-ndvi-scl-strict/1"),
             "landsat": (("landsat_ndvi", "1.0.0"), "landsat-c2-l2-ndvi-qa-strict/1")}
CLEAR_ENOUGH = 0.8


def pct(v: float) -> str:
    if 0 < v < 0.01:
        return "under 1%"
    return f"{round(v * 100)}%"


def tile(sensor: str, item_id: str) -> str:
    """The grid a scene record sits on: Sentinel-2 MGRS tile or Landsat path and row."""
    if sensor == "landsat":
        return item_id.split("_")[2]
    m = next((m for p in S2_IDS if (m := p.fullmatch(item_id))), None)
    return m["tile"] if m else item_id  # unknown form: a grid of its own, never assumed shared


def _label(p: dict[str, Any]) -> str:
    return f"{NAMES[p['sensor']]} {date.fromisoformat(p['date']).strftime('%d %b %Y')}"


def pairs(passes: list[dict[str, Any]], clear: list[dict[str, np.ndarray]], inside: np.ndarray) -> list[dict[str, Any]]:
    """For every two passes: could their NDVI be subtracted, and over how much of the area did both see clearly.
    `clear` holds each pass's clear mask per scene record: a product covers one record, never a union of tiles."""
    out = []
    total = int(inside.sum())
    for (i, a), (j, b) in combinations(enumerate(passes), 2):
        radar = "sentinel1" in (a["sensor"], b["sensor"])
        common = None
        if radar:
            reasons = ["no radar measurement is computed here" if a["sensor"] == b["sensor"]
                       else "radar echo strength and optical reflectance are different quantities; no radar measurement is computed"]
        else:
            mine = {tile(a["sensor"], r): m for r, m in clear[i].items()}
            theirs = {tile(b["sensor"], r): m for r, m in clear[j].items()}
            shared = sorted(set(mine) & set(theirs), key=lambda t: -int((mine[t] & theirs[t] & inside).sum()))
            # The best single grid both have; with none shared, the best any two records share (not subtractable).
            both = [(mine[t], theirs[t]) for t in shared[:1]] or [(x, y) for x in mine.values() for y in theirs.values()]
            common = max(float((x & y & inside).sum()) for x, y in both) / total
            facts = []
            for n, p in enumerate((a, b)):
                op, profile = _PRODUCTS[p["sensor"]]
                grid = (shared[0],) if shared else (p["sensor"], str(n))
                facts.append(ProductFacts(version_id=f"{_label(p)} ({n + 1})", evidence_kind="DERIVED_PRODUCT", operation=op,
                                          profile=profile, crs="grid", transform=grid, shape=(0, 0), aoi_version_id="area",  # type: ignore[arg-type]
                                          acquired_at=p["date"]))
            reasons = evaluate(*facts)["quantitative"]["reasons"]
        out.append({"a": i, "b": j, "a_label": _label(a), "b_label": _label(b), "can_subtract": not reasons,
                    "reasons": reasons, "common_clear_share": common})
    return out


def unanswered(sensors: set[str]) -> list[dict[str, Any]]:
    """Registry properties none of these sensors can inform, with the kinds of method that could."""
    reg = load_registry()
    chosen = {COLLECTIONS[s] for s in sensors}
    covered = {p for e in reg.entries if e.collection in chosen for p in e.observable_properties}
    return [{"property": key, "label": label, "could": [e.label for e in reg.entries
                                                        if key in e.observable_properties and e.collection not in chosen]}
            for key, label in reg.properties.items() if key not in covered]


def findings(out: dict[str, Any], passes: list[dict[str, Any]], pair_list: list[dict[str, Any]],
             unread: int = 0) -> list[dict[str, Any]]:
    share, found = out["class_share"], []

    def add(kind: str, title: str, text: str, rule: str, numbers: dict[str, Any], records: list[str] | None = None,
            action: str | None = None) -> None:
        if unread and kind != "next" and title != "Not read":  # what an unread scene saw is unknown, not nothing
            text = f"{text} This counts only the scenes that could be read."
        found.append({"kind": kind, "title": title, "text": text, "rule": rule, "numbers": numbers,
                      "records": records or [], "action": action,
                      "epistemic_class": None if kind == "next" else "INFERRED"})

    optical = [p for p in passes if p["sensor"] != "sentinel1"]
    radar = [p for p in passes if p["sensor"] == "sentinel1" and p["clear_share"] > 0]
    if unread:
        add("blind_spot", "Not read", f"{unread} scene{'s' if unread > 1 else ''} could not be read, so what "
            f"{'they' if unread > 1 else 'it'} saw is unknown.", "A scene whose quality mask could not be fetched.",
            {"scenes": unread})
    every = [r for p in passes for r in p["item_ids"]]
    best = max(optical, key=lambda p: p["clear_share"], default=None)
    if best and best["clear_share"] == 0:
        add("insight", "What optical scenes saw", "None of these optical scenes saw any of your area clearly.",
            "Share of the area where any optical pass is free of cloud, shadow and defects in its own quality mask.",
            {"clear_share": 0.0, "optical_dates": len(optical)}, every)
    elif best:
        add("insight", "What optical scenes saw",
            f"Together these optical scenes saw {pct(share['clear'])} of your area clearly.",
            "Share of the area where any optical pass is free of cloud, shadow and defects in its own quality mask.",
            {"clear_share": share["clear"], "optical_dates": len(optical)}, every)
        add("insight", "Clearest date", f"{_label(best)} saw {pct(best['clear_share'])} of your area clearly.",
            "The optical pass with the largest clear share.", {"clear_share": best["clear_share"]}, best["item_ids"])
    if radar:
        add("insight", "Radar looked through cloud",
            f"Radar saw up to {pct(max(p['clear_share'] for p in radar))} of your area on {len(radar)} date{'s' if len(radar) > 1 else ''}"
            + (f" and is the only view of {pct(share['radar_only'])} of it." if share["radar_only"] > 0 else "."),
            "Radar footprint over the area; radar records surface structure, not colour.",
            {"radar_only_share": share["radar_only"]}, [r for p in radar for r in p["item_ids"]])

    hidden = out["clear_looks_share"]["0"] - share["not_observed"] - share["not_assessed"]
    if optical and hidden > 0.005:
        add("blind_spot", "Hidden from every optical scene",
            f"{pct(hidden)} of your area has no clear optical view on any of these dates.",
            "Area inside some footprint with no clear optical look.", {"share": hidden}, every)
    if share["not_observed"] > 0.005:
        add("blind_spot", "Outside these scenes", f"{pct(share['not_observed'])} of your area is outside every one of these scenes.",
            "Area outside all footprints. Says nothing about the ground there.", {"share": share["not_observed"]}, every)
    if share["not_assessed"] > 0:
        add("blind_spot", "Not assessed", f"{pct(share['not_assessed'])} of your area could not be assessed because a scene was not read.",
            "Pixels no readable scene decided.", {"share": share["not_assessed"]})
    doubtful = max(optical, key=lambda p: p.get("doubtful_share", 0), default=None)
    if doubtful and doubtful.get("doubtful_share", 0) >= 0.01:
        add("blind_spot", "Seen, but quality doubtful",
            f"On {_label(doubtful)}, {pct(doubtful['doubtful_share'])} of your area counts as clear although its mask says "
            "terrain shadow or unclassified.",
            "Sentinel-2 SCL classes 2 and 7, which the strict method does not exclude.",
            {"share": doubtful["doubtful_share"]}, doubtful["item_ids"])
    good = sorted({p["date"] for p in optical if p["clear_share"] >= 0.5})
    if len(good) >= 2:
        gap, start, end = max(((date.fromisoformat(b) - date.fromisoformat(a)).days, a, b)
                              for a, b in zip(good, good[1:], strict=False))
        add("blind_spot", "Unseen time", f"Up to {gap} day{'s' if gap != 1 else ''} pass between mostly clear views ({start} to {end}). "
            "Nothing in these scenes shows what happened then.",
            "Longest interval between optical dates that saw at least half the area clearly.", {"days": gap})
    elif optical:
        add("blind_spot", "Change cannot be judged",
            f"{'Only one' if good else 'No'} optical date among these saw at least half of your area clearly.",
            "Needs two optical dates that each saw at least half the area clearly.", {"dates": len(good)})
    usable = [p for p in pair_list if p["can_subtract"] and (p["common_clear_share"] or 0) >= 0.5]
    if len(passes) > 1:
        add("insight" if usable else "blind_spot", "Before-and-after comparison",
            f"{usable[0]['a_label']} and {usable[0]['b_label']} can be subtracted and both saw "
            f"{pct(usable[0]['common_clear_share'])} of your area clearly." if usable
            else "No pair of these scenes can be subtracted over at least half of your area.",
            "Same method and grid (the rule used for computed results), and at least half the area clear on both dates.",
            {"pairs": len(pair_list), "usable_pairs": len(usable)})

    if not best or best["clear_share"] < CLEAR_ENOUGH:
        add("next", "Find a clearer date", "Check the other optical scenes of the past year for a day that saw this area.",
            f"No optical date among these saw {pct(CLEAR_ENOUGH)} of the area.", {}, action="find_clearer")
    if not radar and (not best or best["clear_share"] < CLEAR_ENOUGH):
        add("next", "Add a radar scene", "Radar is not stopped by cloud. Tick one on the place page.",
            "Cloud limits the optical view and no radar scene here covers your area.", {})
    if len(optical) >= 1 and not usable:
        add("next", "Choose a comparable pair",
            "Tick two dates from the same satellite family and the same tile that are both mostly clear.",
            "Differences need one method on one grid.", {})
    return found

#!/usr/bin/env python3
"""Fail unless every bundled editorial image is accounted for (G18 asset policy, D-B-4).

Checks: manifest <-> files in apps/web/public/editorial both ways; every variant's SHA-256 appears in
docs/product/ASSET_PROVENANCE.md; each manifest entry has alt, credit, source, licence, licenceUrl;
the licence is not an NC/ND/SA licence; dimensions are present. Exit 0 ok, 1 problem.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / "apps" / "web" / "public"
BANNED = ("NC", "ND", "SA")  # CC BY-NC, -ND, -SA are not acceptable for bundled assets


def main() -> int:
    manifest = json.loads((ROOT / "apps/web/src/shared/editorialImages.json").read_text())["images"]
    prov = (ROOT / "docs/product/ASSET_PROVENANCE.md").read_text()
    errors: list[str] = []
    listed: set[str] = set()
    for key, e in manifest.items():
        for f in ("alt", "credit", "source", "licence", "licenceUrl"):
            if not e.get(f):
                errors.append(f"{key}: missing {f}")
        words = set(str(e.get("licence", "")).replace("-", " ").split())
        if words & set(BANNED):
            errors.append(f"{key}: licence {e['licence']!r} is not acceptable for bundling")
        if not str(e.get("source", "")).startswith("https://"):
            errors.append(f"{key}: source must be an https URL")
        for v in e.get("variants", []):
            p = PUB / v["file"].lstrip("/")
            listed.add(str(p))
            if not p.is_file():
                errors.append(f"{key}: missing file {v['file']}")
                continue
            if not (v.get("width") and v.get("height")):
                errors.append(f"{key}: {v['file']} has no dimensions")
            if hashlib.sha256(p.read_bytes()).hexdigest() not in prov:
                errors.append(f"{key}: sha256 of {v['file']} is not recorded in ASSET_PROVENANCE.md")
    for p in sorted((PUB / "editorial").glob("*")):
        if str(p) not in listed:
            errors.append(f"unlisted file in public/editorial: {p.name}")
    for e in errors:
        print("check_editorial_assets:", e, file=sys.stderr)
    print(f"check_editorial_assets: {len(manifest)} images, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Fail when a root-absolute static asset path referenced by the web app is missing from public/.

Scans apps/web/src and apps/web/index.html. Exit 0 ok, 1 missing asset or nothing found.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "apps" / "web"
REF = re.compile(r"""["'(`](/(?!/)[A-Za-z0-9_./-]+\.(?:woff2?|ttf|otf|jpe?g|png|svg|ico|webp|gif|avif))\b""")
# Not committed on purpose: unknown provenance (Q-14); its usages are a fake per-place preview,
# removed in M03-S0 (H7). Any other missing asset fails.
KNOWN_MISSING = {"/city-thumbnail.jpg": "H7/Q-14, fixed in M03-S0"}


def main() -> int:
    files = [WEB / "index.html", *sorted(p for p in (WEB / "src").rglob("*") if p.is_file())]
    refs: dict[str, set[str]] = {}
    for f in files:
        for m in REF.finditer(f.read_text(encoding="utf-8", errors="replace")):
            refs.setdefault(m.group(1), set()).add(f.relative_to(WEB).as_posix())
    if not refs:
        print("assets: FAIL, no asset references found (scanner broken?)")
        return 1
    missing = []
    for path, users in sorted(refs.items()):
        if (WEB / "public" / path.lstrip("/")).is_file():
            continue
        if path in KNOWN_MISSING:
            print(f"assets: WARNING known-missing {path} ({KNOWN_MISSING[path]}), used by {sorted(users)}")
        else:
            missing.append(f"  {path} used by {sorted(users)}")
    for path in sorted(set(KNOWN_MISSING) - set(refs)):
        print(f"assets: NOTE {path} is no longer referenced; remove it from KNOWN_MISSING")
    if missing:
        print("assets: FAIL, missing from apps/web/public:\n" + "\n".join(missing))
        return 1
    print(f"assets: ok ({len(refs)} referenced paths checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

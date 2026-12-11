#!/usr/bin/env python3
"""Container image vulnerability scan with a pinned Trivy (owner item 4; decision D-F-4).

    uv run python scripts/image_scan.py [--build] [--report FILE]

- Trivy v0.77.0, the binary checked against a pinned sha256. The release was published after the
  March 2026 supply-chain compromise (GHSA-69fq-xp46-6x23, bad v0.69.4-6). No trivy-action or
  setup-trivy is used; CI runs this same script.
- Scans every image the compose files name (dev + prod, all profiles) and the web image, locally:
  only the vulnerability database is downloaded, nothing is uploaded. `--scanners vuln` only, so
  the secret scanner never prints anything from old image layers.
- Policy: any CRITICAL finding fails the scan unless ci/trivyignore.yaml lists it with a reason
  and an expiry date (`expired_at`), which Trivy enforces. HIGH findings are reported, not gated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
VERSION = "0.77.0"
SHA256 = "c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6"  # trivy_0.77.0_Linux-64bit.tar.gz
BINARY_SHA256 = "ced1c210b96d6c27142c6d08b2abcd5a818cc3248c9d98deb23e8f93ed39ac37"  # the extracted `trivy`
URL = f"https://github.com/aquasecurity/trivy/releases/download/v{VERSION}/trivy_{VERSION}_Linux-64bit.tar.gz"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "bso-trivy" / VERSION
IGNORE = ROOT / "ci/trivyignore.yaml"
COMPOSE = ["docker", "compose", "-f", str(ROOT / "infra/docker-compose.yml"), "--profile", "storage", "--profile", "tiler"]
APP_IMAGES = {"api": "bso-scan-api", "worker": "bso-scan-worker", "web": "bso-scan-web", "db": "bso-scan-db"}


def _verified(exe: Path) -> Path:
    got = hashlib.sha256(exe.read_bytes()).hexdigest()
    if got != BINARY_SHA256:
        raise SystemExit(f"{exe} sha256 {got} != pinned {BINARY_SHA256}; delete it and rerun")
    return exe


def trivy() -> Path:
    exe = CACHE / "trivy"
    if exe.exists():
        return _verified(exe)  # checked on every run: a cached binary is not trusted by location
    CACHE.mkdir(parents=True, exist_ok=True)
    tgz = CACHE / "trivy.tar.gz"
    urllib.request.urlretrieve(URL, tgz)  # noqa: S310 (fixed https URL, checked below)
    got = hashlib.sha256(tgz.read_bytes()).hexdigest()
    if got != SHA256:
        tgz.unlink()
        raise SystemExit(f"trivy download sha256 {got} != pinned {SHA256}; refusing to run it")
    with tarfile.open(tgz) as t:
        t.extract("trivy", CACHE, filter="data")
    tgz.unlink()
    exe.chmod(0o755)
    return _verified(exe)


def build() -> None:
    for svc, tag in (("api", APP_IMAGES["api"]), ("worker", APP_IMAGES["worker"])):
        df = "apps/api/Dockerfile" if svc == "api" else "worker/Dockerfile"
        subprocess.run(["docker", "build", "-q", "-f", str(ROOT / df), "-t", tag, str(ROOT)], check=True,
                       stdout=subprocess.DEVNULL)
    for tag, ctx in ((APP_IMAGES["web"], ROOT / "apps/web"), (APP_IMAGES["db"], ROOT / "infra/db")):
        subprocess.run(["docker", "build", "-q", "--pull", "-t", tag, str(ctx)], check=True, stdout=subprocess.DEVNULL)


def third_party() -> list[str]:
    r = subprocess.run([*COMPOSE, "config", "--images"], capture_output=True, text=True, check=True)
    # Digest-pinned third-party images, plus the test-only PostGIS base the derived db image patches.
    test = subprocess.run(["docker", "compose", "-f", str(ROOT / "infra/docker-compose.test.yml"), "config", "--images"],
                          capture_output=True, text=True, check=True)
    images = set((r.stdout + test.stdout).split())
    local = {i for i in images if i.endswith(":local") or i.startswith(("infra-", "bso-test-"))}  # built here, scanned as bso-scan-*
    unpinned = sorted(i for i in images - local if "@sha256:" not in i)
    if unpinned:
        raise SystemExit(f"third-party images without a digest pin (not scanned reproducibly): {unpinned}")
    return sorted(i for i in images if "@sha256:" in i)


def scan(exe: Path, image: str, kind: str = "image") -> dict[str, Any]:
    extra = ["--include-dev-deps"] if kind == "fs" else []
    r = subprocess.run([str(exe), kind, *extra,"--scanners", "vuln", "--format", "json", "--quiet",
                        "--disable-telemetry", "--skip-version-check", "--ignorefile", str(IGNORE),
                        "--timeout", "15m", image], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"trivy failed on {image}: {r.stderr[-800:]}")
    vulns = [v for res in json.loads(r.stdout).get("Results") or [] for v in res.get("Vulnerabilities") or []]
    by_sev = Counter(v["Severity"] for v in vulns)
    critical = [{"id": v["VulnerabilityID"], "pkg": v["PkgName"], "installed": v["InstalledVersion"],
                 "fixed": v.get("FixedVersion") or None, "title": (v.get("Title") or "")[:100]}
                for v in vulns if v["Severity"] == "CRITICAL"]
    high_fixable = sum(1 for v in vulns if v["Severity"] == "HIGH" and v.get("FixedVersion"))
    return {"image": image, "counts": dict(by_sev), "critical": critical, "high_fixable": high_fixable}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true", help="build the app images first")
    ap.add_argument("--report", type=Path)
    ap.add_argument("--lockfiles", action="store_true", help="audit the dependency lockfiles instead of images")
    ap.add_argument("--sbom", type=Path, help="also write a CycloneDX SBOM per app image into this directory")
    a = ap.parse_args()
    exe = trivy()
    if a.build:
        build()
    if a.sbom:
        a.sbom.mkdir(parents=True, exist_ok=True)
        for name, image in APP_IMAGES.items():
            subprocess.run([str(exe), "image", "--format", "cyclonedx", "--quiet", "--disable-telemetry",
                            "--skip-version-check", "--output", str(a.sbom / f"{name}.cdx.json"), image], check=True)
    if a.lockfiles:
        results = [scan(exe, str(ROOT / f), "fs") for f in ("uv.lock", "apps/web/package-lock.json")]
    else:
        results = [scan(exe, i) for i in [*APP_IMAGES.values(), *third_party()]]
    for res in results:
        c = res["counts"]
        print(f"{res['image'][:90]}: CRITICAL {c.get('CRITICAL', 0)}, HIGH {c.get('HIGH', 0)} "
              f"({res['high_fixable']} fixable), MEDIUM {c.get('MEDIUM', 0)}, LOW {c.get('LOW', 0)}")
        for v in res["critical"]:
            print(f"    CRITICAL {v['id']} {v['pkg']} {v['installed']} -> {v['fixed'] or 'no fix'}: {v['title']}")
    if a.report:
        a.report.write_text(json.dumps({"trivy": VERSION, "results": results}, indent=1))
    failed = [r["image"] for r in results if r["critical"]]
    print(f"image_scan: trivy {VERSION}, {len(results)} targets, {len(failed)} with unexcepted CRITICAL findings")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

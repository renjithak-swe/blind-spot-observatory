#!/usr/bin/env python3
"""Real-stack storage and raster check (owner item 3, M02 foundation closure).

Runs the shipped dev compose in a disposable project (bso-storagecheck, `down -v` at the end):
1. MinIO identities: the tiler may only read bso-products/jobs/*; the worker may put/get there
   but not delete, and neither reaches another bucket. Each permission is exercised for real.
2. The tiler container: read-only root, writable bounded /tmp.
3. The real chain: investigation + AOI -> Earth Search discovery -> evidence registration ->
   NDVI experiment -> the real worker fetches the band COGs, computes, uploads with its scoped
   key and publishes under the fence -> the manifest names the object -> the object's bytes match
   the manifest checksum -> the owner gets PNG tiles through the API (tiler reads with its
   read-only key); a guest and another account get 404.

Needs Docker and outbound https to Earth Search (public, no credentials). Prints one line per
check and exits 1 on any failure. Not part of ci-local (network, about 2 minutes; since M04-S3 the worker reads
AOI windows, a few MB, instead of ~480 MB of whole bands).
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
COMPOSE: list[str] = []


def use_project(project: str) -> None:
    """Point every compose call at `project` (dev compose + the isolated-port override)."""
    COMPOSE[:] = ["docker", "compose", "-p", project, "-f", str(ROOT / "infra/docker-compose.yml"),
                  "-f", str(ROOT / "infra/docker-compose.isolated.yml"), "--profile", "storage", "--profile", "tiler"]


use_project("bso-storagecheck")
API = "http://127.0.0.1:18000"
# Bellandur Lake, Bengaluru: about 2.7 x 2.2 km, well inside the pixel budget.
AOI = {"type": "Polygon", "coordinates": [[[77.655, 12.925], [77.68, 12.925], [77.68, 12.945],
                                           [77.655, 12.945], [77.655, 12.925]]]}
failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}{(': ' + detail) if detail else ''}", flush=True)
    if not ok:
        failures.append(name)


def compose(*args: str, check_rc: bool = True, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    r = subprocess.run([*COMPOSE, *args], capture_output=True, text=True, input=input_text)
    if check_rc and r.returncode != 0:
        tail = "\n".join((r.stdout + r.stderr).splitlines()[-20:])
        raise SystemExit(f"compose {' '.join(args)} failed ({r.returncode}):\n{tail}")
    return r


def mc(script: str) -> subprocess.CompletedProcess[str]:
    """Run a shell script with mc in the storage-init image (default network, reaches storage)."""
    return compose("run", "--rm", "--no-deps", "-T", "--entrypoint", "sh", "storage-init", "-c", script, check_rc=False)


def storage_permissions() -> None:
    setup = mc("""set -e
mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null
mc mb --ignore-existing root/bso-private >/dev/null
echo secret | mc pipe root/bso-private/x.txt >/dev/null
echo product | mc pipe root/bso-products/jobs/probe/seed.txt >/dev/null""")
    check("setup probe objects as root", setup.returncode == 0, setup.stderr.strip()[-200:])
    cases = [
        # (who, command, should succeed)
        ("tiler", "mc cat t/bso-products/jobs/probe/seed.txt", True),
        ("tiler", "echo x | mc pipe t/bso-products/jobs/probe/tiler-put.txt", False),
        ("tiler", "echo x | mc pipe t/bso-products/jobs/probe/seed.txt", False),  # overwrite
        ("tiler", "mc rm t/bso-products/jobs/probe/seed.txt", False),
        ("tiler", "mc ls t/bso-products/", False),
        ("tiler", "mc cat t/bso-private/x.txt", False),
        ("worker", "echo x | mc pipe t/bso-products/jobs/probe/worker-put.txt", True),
        ("worker", "mc cat t/bso-products/jobs/probe/worker-put.txt", True),
        ("worker", "mc rm t/bso-products/jobs/probe/worker-put.txt", False),
        ("worker", "echo x | mc pipe t/bso-products/outside.txt", False),
        ("worker", "mc cat t/bso-private/x.txt", False),
        ("worker", "mc rb --force t/bso-products", False),
    ]
    keys = {"tiler": ("bso-tiler", "bso_dev_tiler_secret"), "worker": ("bso-worker", "bso_dev_worker_secret")}
    for who, cmd, allowed in cases:
        user, secret = keys[who]
        r = mc(f"mc alias set t http://storage:9000 {user} {secret} >/dev/null && {cmd}")
        out = r.stdout + r.stderr
        denied = any(m in out for m in ("Access Denied", "AccessDenied", "Insufficient permissions"))
        ok = r.returncode == 0 if allowed else (r.returncode != 0 and denied)
        check(f"{who}: {cmd.split(' t/')[0].strip()} {cmd.split(' t/')[-1]} -> {'allowed' if allowed else 'denied'}",
              ok, "" if ok else (r.stdout + r.stderr).strip()[-200:])
    still = mc('mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && mc cat root/bso-products/jobs/probe/seed.txt')
    check("seed object unchanged after denied tiler overwrite/delete", still.stdout.strip() == "product", still.stdout.strip())
    # Review finding 5: the policy cannot forbid PutObject on an existing key, so (a) the worker's own
    # upload path must refuse to replace one, and (b) versioning must keep the original if a raw put does.
    r = compose("run", "--rm", "--no-deps", "-T", "worker", "python", "-c", """
import asyncio, hashlib, pathlib, sys
from bso_worker.config import settings
from bso_worker.jobs import S3Storage, StorageError
p = pathlib.Path(settings.work_dir) / 'probe.bin'; p.write_bytes(b'probe')
st = S3Storage(endpoint_url=settings.s3_endpoint_url, access_key=settings.s3_access_key,
               secret_key=settings.s3_secret_key, bucket=settings.s3_bucket, region=settings.s3_region)
sha = hashlib.sha256(b'probe').hexdigest()
asyncio.run(st.put(p, 'jobs/probe/once.bin', sha, 5))
try:
    asyncio.run(st.put(p, 'jobs/probe/once.bin', sha, 5))
except StorageError as e:
    cause = repr(e.__cause__)
    ok = '412' in cause or 'PreconditionFailed' in cause
    print('refused' if ok else 'failed for another reason', cause[:160]); sys.exit(0 if ok else 1)
print('second put replaced the object'); sys.exit(1)""", check_rc=False)
    check("worker upload path never replaces an existing key (If-None-Match -> 412)", r.returncode == 0,
          (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1][:200])
    r = mc("""mc alias set t http://storage:9000 bso-worker bso_dev_worker_secret >/dev/null &&
echo replaced | mc pipe t/bso-products/jobs/probe/worker-put.txt >/dev/null &&
mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null &&
mc ls --versions root/bso-products/jobs/probe/worker-put.txt | wc -l""")
    versions = r.stdout.strip().splitlines()[-1:] or ["0"]
    check("raw worker overwrite keeps the original as an older version", r.returncode == 0 and versions[0].strip() == "2",
          (r.stdout + r.stderr).strip()[-200:])


def tiler_filesystem() -> None:
    r = compose("exec", "-T", "tiler", "sh", "-c", "touch /probe", check_rc=False)
    check("tiler: write to / refused (read-only root)", r.returncode != 0, r.stderr.strip()[-120:])
    r = compose("exec", "-T", "tiler", "sh", "-c", "touch /tmp/probe && rm /tmp/probe && df -h /tmp | tail -1", check_rc=False)
    check("tiler: /tmp writable and bounded", r.returncode == 0 and "256" in r.stdout, r.stdout.strip())
    # T22: no egress at runtime, so a redirect, private address or rebound name cannot be reached
    for name, code in (
        ("https to the internet", "import urllib.request as u; u.urlopen('https://example.com', timeout=5)"),
        ("cloud metadata address", "import urllib.request as u; u.urlopen('http://169.254.169.254/', timeout=5)"),
        ("GDAL /vsicurl/ to an allowed public COG host",
         "import rasterio; rasterio.open('/vsicurl/https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/"
         "sentinel-2-c1-l2a/43/P/GQ/2026/11/S2C_T43PGQ_20261123T052047_L2A/B04.tif')"),
    ):
        r = compose("exec", "-T", "tiler", "python", "-c", code, check_rc=False)
        check(f"tiler: no egress ({name})", r.returncode != 0, (r.stderr.strip().splitlines() or [""])[-1][:140])
    cid = compose("ps", "-q", "tiler").stdout.strip()
    mem = subprocess.run(["docker", "inspect", "-f", "{{.HostConfig.Memory}}", cid], capture_output=True, text=True)
    check("tiler: cgroup memory limit set (OOM stays in the container)", mem.stdout.strip() == str(2 * 1024**3),
          mem.stdout.strip())


def tile_xy(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


def token(c: httpx.Client, name: str) -> dict[str, str]:
    r = c.post("/api/v1/auth/token", data={"username": name})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def real_chain() -> dict[str, str]:
    """The real NDVI chain; returns the ids it created (empty on failure)."""
    c = httpx.Client(base_url=API, timeout=120)
    owner, other = token(c, "storagecheck-owner"), token(c, "storagecheck-other")
    inv = c.post("/api/v1/investigations", headers=owner,
                 json={"slug": f"storagecheck-{int(time.time())}", "title": "Storage check (synthetic)"})
    check("create investigation", inv.status_code == 201, inv.text[:200])
    inv_id = inv.json()["investigation_id"]
    aoi = c.post(f"/api/v1/investigations/{inv_id}/aoi", headers=owner, json={"name": "Bellandur", "geojson": AOI})
    check("set AOI", aoi.status_code == 201, aoi.text[:200])
    end = datetime.now(UTC)
    search = c.post("/api/v1/discovery/search", headers=owner, json={
        "provider": "earth_search", "collection": "sentinel2_l2a_collection1", "aoi": AOI,
        "datetime": {"start": (end - timedelta(days=180)).isoformat(), "end": end.isoformat()},
        "filters": {"maximumSceneCloudCover": 20}, "maxItems": 20})
    items = search.json().get("items", []) if search.status_code == 200 else []
    check("Earth Search discovery returns scenes", bool(items), search.text[:200] if not items else f"{len(items)} scenes")
    if not items:
        return {}
    item = min(items, key=lambda i: i["scene_cloud_cover"].get("value") or 100)
    reg = c.post(f"/api/v1/investigations/{inv_id}/evidence", headers=owner, json={
        "provider": "earth_search", "collection": "sentinel2_l2a_collection1", "provider_item_id": item["provider_item_id"]})
    check("register evidence", reg.status_code in (200, 201), reg.text[:200])
    exp = c.post("/api/v1/processing-experiments", headers=owner, json={
        "investigation_id": inv_id, "name": "Storage check NDVI", "operation_name": "sentinel2_ndvi",
        "operation_version": "2.0.0", "parameters": {"cloud_mask_policy": "strict"},
        "inputs": [{"evidence_version_id": reg.json()["evidence_version_id"], "input_role": "scene"}],
        "aoi_version_id": aoi.json()["aoi_id"]})
    check("create experiment", exp.status_code == 201, exp.text[:200])
    exp_id = exp.json()["experiment_id"]
    job = c.post(f"/api/v1/processing-experiments/{exp_id}/jobs", headers={**owner, "Idempotency-Key": f"storagecheck-{exp_id}"})
    check("queue job", job.status_code in (200, 201, 202), job.text[:200])
    if job.status_code not in (200, 201, 202):
        return {}
    job_id = job.json()["job_id"]
    compose("up", "-d", "--build", "worker")
    status, body, took = wait_job(c, owner, job_id)
    check(f"real worker finished the NDVI job ({item['provider_item_id']})", status == "SUCCEEDED",
          f"{status} in {took:.0f}s {body.get('error_code') or ''} {(body.get('error_detail') or '')[:160]}")
    if status != "SUCCEEDED":
        print(compose("logs", "--tail", "40", "worker", check_rc=False).stdout)
        return {}
    manifest = c.get(f"/api/v1/processing-experiments/{exp_id}/manifest", headers=owner).json().get("manifest") or {}
    out = manifest.get("output") or {}
    uri, sha = str(out.get("s3_uri", "")), str(out.get("sha256", ""))
    check("manifest names a products-bucket object under jobs/", uri.startswith("s3://bso-products/jobs/"), uri)
    stored_matches_manifest("NDVI", uri, sha)
    method = manifest.get("method") or {}
    stats = method.get("statistics") or {}
    cal = [d.get("calibration") or {} for d in manifest.get("input_details") or []]
    check("NDVI 2.0.0: calibration declared by the source, applied once, recorded per band",
          [d.get("band") for d in manifest.get("input_details") or []] == ["nir", "red", "scl"]
          and all(x.get("scale") == 0.0001 and x.get("representation") in ("raw", "pre_adjusted") for x in cal[:2])
          and all(d.get("etag") for d in manifest.get("input_details") or []),
          f"{[(x.get('offset'), x.get('representation')) for x in cal[:2]]}")
    check("NDVI 2.0.0: area statistics over the AOI polygon, unvalidated profile",
          stats.get("aoi_area_m2", 0) > 0 and 0 <= (stats.get("usable_coverage") or 0) <= 1.01
          and method.get("profile", {}).get("validation") == "NOT_VALIDATED",
          f"AOI {stats.get('aoi_area_m2', 0) / 1e6:.3f} km², valid {stats.get('valid_area_m2', 0) / 1e6:.3f} km², "
          f"coverage {stats.get('usable_coverage')}, mean {(stats.get('ndvi') or {}).get('mean_area_weighted')}, "
          f"excluded {stats.get('excluded_area_m2')}")
    x, y = tile_xy(77.6675, 12.935, 13)
    path = f"/api/v1/processing-experiments/{exp_id}/tiles/13/{x}/{y}.png"
    t = c.get(path, headers=owner)
    check("owner tile through API -> tiler (read-only key) -> MinIO", t.status_code == 200
          and t.headers.get("content-type") == "image/png" and t.content[:8] == b"\x89PNG\r\n\x1a\n",
          f"{t.status_code} {t.headers.get('content-type')} {len(t.content)} B {t.headers.get('cache-control')}")
    check("tile is private, no-store", t.headers.get("cache-control") == "private, no-store")
    check("guest tile -> 404", c.get(path).status_code == 404)
    check("other account tile -> 404", c.get(path, headers=other).status_code == 404)
    point_inspection(c, owner, other, exp_id, uri)
    stale_sweep(uri, sha)
    panning_burst(c, owner, exp_id)
    source_preview(c, owner, inv_id, reg.json()["evidence_version_id"], aoi.json()["aoi_id"])
    missingness_check(c, owner, other, inv_id, reg.json()["evidence_version_id"], aoi.json()["aoi_id"])
    difference_chain(c, owner, inv_id, aoi.json()["aoi_id"], items, item, reg.json()["evidence_version_id"])
    return {"investigation_id": inv_id, "experiment_id": exp_id, "tile_path": path, "object_uri": uri}


def derived_version_of(c: httpx.Client, owner: dict[str, str], inv_id: str, source_version: str) -> str | None:
    """The NDVI 2.0.0 product evidence version derived from one source version (provenance)."""
    for ev in c.get(f"/api/v1/investigations/{inv_id}/evidence", headers=owner).json():
        if ev["evidence_kind"] != "DERIVED_PRODUCT" or not ev["title"].startswith("sentinel2_ndvi v2.0.0"):
            continue
        for v in c.get(f"/api/v1/evidence/{ev['id']}/versions", headers=owner).json():
            trace = c.get(f"/api/v1/provenance/evidence-version/{v['id']}", headers=owner).json()
            if trace.get("derived_from") == [source_version]:
                return str(v["id"])
    return None


def difference_chain(c: httpx.Client, owner: dict[str, str], inv_id: str, aoi_id: str,
                     items: list[dict[str, Any]], first: dict[str, Any], first_version: str) -> None:
    """M05-S2: a second date on the same MGRS tile -> NDVI 2.0.0 -> server compatibility ->
    ndvi_difference over the common validity mask; and a refusal for raw scenes."""
    grid = (first.get("acquisition_key") or "").split("|")[1:2]
    later = [i for i in items if i is not first and (i.get("acquisition_key") or "").split("|")[1:2] == grid
             and i["acquired_at"][:10] != first["acquired_at"][:10]]
    check("a second acquisition on the same tile", bool(later), f"tile {grid}")
    if not later:
        return
    second = min(later, key=lambda i: i["scene_cloud_cover"].get("value") or 100)
    reg = c.post(f"/api/v1/investigations/{inv_id}/evidence", headers=owner, json={
        "provider": "earth_search", "collection": "sentinel2_l2a_collection1", "provider_item_id": second["provider_item_id"]})
    exp = c.post("/api/v1/processing-experiments", headers=owner, json={
        "investigation_id": inv_id, "name": "Storage check NDVI (second date)", "operation_name": "sentinel2_ndvi",
        "operation_version": "2.0.0", "parameters": {"cloud_mask_policy": "strict"}, "aoi_version_id": aoi_id,
        "inputs": [{"evidence_version_id": reg.json()["evidence_version_id"], "input_role": "scene"}]})
    job = c.post(f"/api/v1/processing-experiments/{exp.json()['experiment_id']}/jobs",
                 headers={**owner, "Idempotency-Key": f"storagecheck-{exp.json()['experiment_id']}"})
    status, body, took = wait_job(c, owner, job.json()["job_id"])
    check(f"NDVI 2.0.0 on the second date ({second['provider_item_id']})", status == "SUCCEEDED",
          f"{status} in {took:.0f}s {body.get('error_code') or ''}")
    if status != "SUCCEEDED":
        return
    a = derived_version_of(c, owner, inv_id, first_version)
    b = derived_version_of(c, owner, inv_id, reg.json()["evidence_version_id"])
    check("both NDVI products are evidence versions", bool(a and b), f"{a} {b}")
    if not (a and b):
        return
    verdict = c.get(f"/api/v1/evidence-versions/{a}/compatibility/{b}", headers=owner).json()
    check("server: the two NDVI products may be subtracted", verdict["quantitative"]["allowed"], str(verdict))
    raw = c.get(f"/api/v1/evidence-versions/{reg.json()['evidence_version_id']}/compatibility/{b}", headers=owner).json()
    check("server: a raw scene and a product may not", not raw["quantitative"]["allowed"] and raw["visual"]["allowed"],
          "; ".join(raw["quantitative"]["reasons"]))
    by_date = sorted([(first["acquired_at"], a), (second["acquired_at"], b)])
    diff = c.post("/api/v1/processing-experiments", headers=owner, json={
        "investigation_id": inv_id, "name": "Storage check NDVI difference", "operation_name": "ndvi_difference",
        "operation_version": "1.0.0", "aoi_version_id": aoi_id,
        "inputs": [{"evidence_version_id": v, "input_role": role, "input_order": n}
                   # deliberately newest first: the server must order by acquisition time, not by the client
                   for n, ((_, v), role) in enumerate(zip(reversed(by_date), ("earlier", "later"), strict=True))]})
    check("create difference experiment", diff.status_code == 201, diff.text[:300])
    if diff.status_code != 201:
        return
    did = diff.json()["experiment_id"]
    job = c.post(f"/api/v1/processing-experiments/{did}/jobs", headers={**owner, "Idempotency-Key": f"storagecheck-{did}"})
    status, body, took = wait_job(c, owner, job.json()["job_id"])
    check("real worker staged both products and computed the difference", status == "SUCCEEDED",
          f"{status} in {took:.0f}s {body.get('error_code') or ''} {(body.get('error_detail') or '')[:160]}")
    if status != "SUCCEEDED":
        return
    m = c.get(f"/api/v1/processing-experiments/{did}/manifest", headers=owner).json().get("manifest") or {}
    st = (m.get("method") or {}).get("statistics") or {}
    times = [str(d.get("source_acquired_at")) for d in m.get("input_details", [])]
    check("server ordered the difference by acquisition time (client sent newest first)",
          len(times) == 2 and times[0] < times[1] and times[0][:10] == by_date[0][0][:10], str(times))
    check("difference manifest: inputs by checksum, common valid area, unvalidated",
          [d.get("role") for d in m.get("input_details", [])] == ["earlier", "later"]
          and all(d.get("sha256") for d in m["input_details"]) and st.get("common_valid_area_m2", 0) > 0
          and m["method"]["profile"]["validation"] == "NOT_VALIDATED",
          f"{by_date[0][0][:10]} -> {by_date[1][0][:10]}: common {st.get('common_valid_area_m2', 0) / 1e6:.3f} km², "
          f"missing {st.get('missing_area_m2')}, mean diff {(st.get('difference') or {}).get('mean_area_weighted')}")
    stored_matches_manifest("NDVI difference", str(m["output"]["s3_uri"]), str(m["output"]["sha256"]))
    x, y = tile_xy(77.6675, 12.935, 14)
    tile = f"/api/v1/processing-experiments/{did}/tiles/14/{x}/{y}.png"
    t = c.get(tile, headers=owner)
    check("difference tile: owner PNG (rdbu render rule), guest 404", t.status_code == 200
          and t.content[:8] == b"\x89PNG\r\n\x1a\n" and c.get(tile).status_code == 404, f"{t.status_code} {len(t.content)} B")
    replay_check(c, owner, exp.json()["experiment_id"], "NDVI 2.0.0 (source reads pinned by ETag)")
    replay_check(c, owner, did, "NDVI difference (products pinned by sha256)")


def replay_check(c: httpx.Client, owner: dict[str, str], exp_id: str, label: str) -> None:
    """T34: replay a published result with pinned inputs and compare with the stored one."""
    r = c.post(f"/api/v1/processing-experiments/{exp_id}/replay", headers=owner)
    check(f"replay {label}: experiment", r.status_code == 201, r.text[:200])
    if r.status_code != 201:
        return
    rid = r.json()["experiment_id"]
    job = c.post(f"/api/v1/processing-experiments/{rid}/jobs", headers={**owner, "Idempotency-Key": f"storagecheck-{rid}"})
    status, body, took = wait_job(c, owner, job.json()["job_id"])
    rep = ((c.get(f"/api/v1/processing-experiments/{rid}/manifest", headers=owner).json().get("manifest") or {})
           .get("method") or {}).get("replay") or {}
    check(f"replay {label}: reproduced within tolerance", status == "SUCCEEDED" and rep.get("reproduced") is True,
          f"{status} in {took:.0f}s {body.get('error_code') or ''} max |diff| {rep.get('max_abs_difference')} over "
          f"{rep.get('compared_pixels')} px, stats equal {rep.get('statistics_equal')}, pinned {rep.get('inputs_pinned')}")


_FIND_POINTS = """
import json, sys, numpy as np, rasterio
from rasterio.warp import transform
with rasterio.open(sys.argv[1]) as d:
    a, t = d.read(1), d.transform
    inner = lambda m: [(r, c) for r, c in np.argwhere(m) if 2 < r < a.shape[0] - 3 and 2 < c < a.shape[1] - 3]
    out = {}
    for kind, m in (("valid", np.isfinite(a)), ("masked", np.isnan(a))):
        cells = inner(m)
        if cells:
            r, c = cells[len(cells) // 2]
            x, y = t * (c + 0.5, r + 0.5)
            lon, lat = transform(d.crs, "EPSG:4326", [x], [y])
            out[kind] = [lon[0], lat[0], float(a[r, c]) if kind == "valid" else None]
    print(json.dumps(out))
"""


def point_inspection(c: httpx.Client, owner: dict[str, str], other: dict[str, str], exp_id: str, uri: str) -> None:
    """M05-S5 pixel inspection against the real tiler: a valid pixel gives its stored value, a masked
    pixel inside the raster gives null (never 0, invariant 1); hidden from other accounts."""
    r = compose("exec", "-T", "tiler", "python", "-c", _FIND_POINTS, uri, check_rc=False)
    pts = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
    check("point inspection: found a valid and a masked pixel inside the product", {"valid", "masked"} <= pts.keys(),
          r.stderr[-200:] or str(pts))
    for kind, (lon, lat, want) in pts.items():
        a = c.get(f"/api/v1/processing-experiments/{exp_id}/point/{lon:.7f}/{lat:.7f}", headers=owner)
        got = a.json() if a.status_code == 200 else {}
        ok = got.get("inside_raster") is True and (
            got.get("value") is None if kind == "masked"
            else got.get("value") is not None and abs(got["value"] - want) < 1e-6)
        check(f"point inspection: {kind} pixel -> {'null, not 0' if kind == 'masked' else 'the stored value'}", ok,
              f"{a.status_code} {got} (raster {want})")
    if pts:
        lon, lat, _ = pts["valid"] if "valid" in pts else next(iter(pts.values()))
        hidden = c.get(f"/api/v1/processing-experiments/{exp_id}/point/{lon:.7f}/{lat:.7f}", headers=other)
        check("point inspection hidden from another account", hidden.status_code == 404, str(hidden.status_code))


def stale_sweep(published_uri: str, published_sha: str) -> None:
    """T07: an object a fenced-out attempt uploaded is found and removed by the operator sweep;
    the published object is not touched."""
    import uuid as _uuid
    key = f"jobs/{_uuid.uuid4()}/{_uuid.uuid4()}/output.tif"
    put = mc('mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && '
             f"echo stale | mc pipe root/bso-products/{key}")
    check("plant an unpublished attempt object", put.returncode == 0, put.stderr[-200:])
    sweep = [sys.executable, str(ROOT / "scripts/sweep_stale_products.py"), "--project", COMPOSE[3], "--min-age-hours", "0"]
    dry = subprocess.run(sweep, capture_output=True, text=True)
    check("sweep dry run lists it and nothing published", dry.returncode == 0 and f"stale  {key}" in dry.stdout
          and published_uri.removeprefix("s3://bso-products/") not in dry.stdout, dry.stdout[-300:] + dry.stderr[-200:])
    rm = subprocess.run([*sweep, "--delete"], capture_output=True, text=True)
    gone = mc('mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && '
              f"mc stat root/bso-products/{key}")
    check("sweep --delete removes it", rm.returncode == 0 and gone.returncode != 0, rm.stdout[-200:])
    stored_matches_manifest("published NDVI after the sweep", published_uri, published_sha)


def stored_matches_manifest(what: str, uri: str, sha: str) -> None:
    """The asset checksum: the object's bytes in MinIO hash to what the manifest recorded."""
    obj = subprocess.run([*COMPOSE, "run", "--rm", "--no-deps", "-T", "--entrypoint", "sh", "storage-init", "-c",
                          'mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && '
                          f"mc cat root/{uri.removeprefix('s3://')}"],
                         capture_output=True)
    actual = hashlib.sha256(obj.stdout).hexdigest()
    check(f"{what}: stored object bytes match the manifest sha256", obj.returncode == 0 and actual == sha,
          f"{len(obj.stdout)} bytes")


def wait_job(c: httpx.Client, owner: dict[str, str], job_id: str) -> tuple[str, dict[str, Any], float]:
    started, status, body = time.monotonic(), "", {}
    while time.monotonic() - started < 1800:  # the worker child's own wall cap
        body = c.get(f"/api/v1/processing-jobs/{job_id}", headers=owner).json()
        status = body.get("status", "")
        if status in ("SUCCEEDED", "FAILED", "CANCELLED"):
            break
        time.sleep(5)
    return status, body, time.monotonic() - started


def missingness_check(c: httpx.Client, owner: dict[str, str], other: dict[str, str], inv_id: str,
                      version_id: str, aoi_id: str) -> None:
    """M06-S1 on the real scene: six exclusive classes whose areas close on the AOI polygon, an
    assessment that creates no evidence, a categorical tile, and a reproducing replay."""
    evidence_before = len(c.get(f"/api/v1/investigations/{inv_id}/evidence", headers=owner).json())
    exp = c.post("/api/v1/processing-experiments", headers=owner, json={
        "investigation_id": inv_id, "name": "Storage check missingness", "operation_name": "missingness",
        "operation_version": "1.0.0", "parameters": {"policy": "s2-l2a-missingness/1"}, "aoi_version_id": aoi_id,
        "inputs": [{"evidence_version_id": version_id, "input_role": "SCENE", "input_order": 0}]})
    check("missingness experiment", exp.status_code == 201, exp.text[:200])
    if exp.status_code != 201:
        return
    mid = exp.json()["experiment_id"]
    job = c.post(f"/api/v1/processing-experiments/{mid}/jobs", headers={**owner, "Idempotency-Key": f"storagecheck-{mid}"})
    status, body, took = wait_job(c, owner, job.json()["job_id"])
    check("missingness 1.0.0 job SUCCEEDED", status == "SUCCEEDED", f"{status} in {took:.0f}s {body.get('error_code') or ''} "
          f"{body.get('error_detail') or ''}")
    if status != "SUCCEEDED":
        return
    m = c.get(f"/api/v1/processing-experiments/{mid}/manifest", headers=owner).json()["manifest"]
    a = (m.get("method") or {}).get("assessment") or {}
    areas = a.get("class_area_m2") or {}
    closure = (a.get("closure") or {}).get("relative_error")
    check("missingness: six exclusive classes close on the AOI polygon within tolerance",
          set(areas) == {"outside_footprint", "nodata", "obscured", "invalid_for_method", "unknown", "valid"}
          and closure is not None and closure <= (a.get("closure") or {}).get("tolerance", 0)
          and abs(sum(areas.values()) - a.get("aoi_area_m2", 0)) <= a.get("aoi_area_m2", 0) * 0.005,
          f"AOI {a.get('aoi_area_m2', 0) / 1e6:.4f} km², closure {closure}, "
          + ", ".join(f"{k} {v / 1e4:.2f} ha" for k, v in areas.items()))
    check("missingness: policy recorded, not validated; scope names the exact evidence version",
          (m["method"].get("policy") or {}).get("validation") == "NOT_VALIDATED"
          and (m["method"].get("scope") or {}).get("evidence_version_id") == version_id, str(m["method"].get("scope")))
    stored_matches_manifest("missingness", str(m["output"]["s3_uri"]), str(m["output"]["sha256"]))
    check("missingness creates no evidence (an assessment, not an observation)",
          len(c.get(f"/api/v1/investigations/{inv_id}/evidence", headers=owner).json()) == evidence_before)
    x, y = tile_xy(77.6675, 12.935, 14)
    t = c.get(f"/api/v1/processing-experiments/{mid}/tiles/14/{x}/{y}.png", headers=owner)
    check("missingness tile: categorical colormap rendered; other account 404",
          t.status_code == 200 and t.content[:8] == b"\x89PNG\r\n\x1a\n"
          and c.get(f"/api/v1/processing-experiments/{mid}/tiles/14/{x}/{y}.png", headers=other).status_code == 404,
          f"{t.status_code} {len(t.content)} B")
    replay_check(c, owner, mid, "missingness (source reads pinned by ETag)")


def source_preview(c: httpx.Client, owner: dict[str, str], inv_id: str, version_id: str, aoi_id: str) -> None:
    """M04-S4: the provider's true-colour asset, clipped to the area by the real worker, served as
    tiles through the same fence, manifest and read-only tiler key; guests get 404."""
    exp = c.post("/api/v1/processing-experiments", headers=owner, json={
        "investigation_id": inv_id, "name": "Source preview", "operation_name": "source_preview",
        "operation_version": "1.0.0", "inputs": [{"evidence_version_id": version_id, "input_role": "scene"}],
        "aoi_version_id": aoi_id})
    check("source preview: create experiment", exp.status_code == 201, exp.text[:200])
    exp_id = exp.json()["experiment_id"]
    job = c.post(f"/api/v1/processing-experiments/{exp_id}/jobs", headers={**owner, "Idempotency-Key": f"preview-{exp_id}"})
    status, body, took = wait_job(c, owner, job.json()["job_id"])
    check("source preview: real worker clipped the visual asset", status == "SUCCEEDED",
          f"{status} in {took:.0f}s {body.get('error_code') or ''} {(body.get('error_detail') or '')[:160]}")
    if status != "SUCCEEDED":
        return
    m = c.get(f"/api/v1/processing-experiments/{exp_id}/manifest", headers=owner).json().get("manifest") or {}
    read = (m.get("input_details") or [{}])[0]
    check("source preview: manifest names the visual asset and its ETag", read.get("band") == "visual"
          and bool(read.get("etag")) and m.get("operation", {}).get("name") == "source_preview",
          f"{read.get('href', '')[-60:]} etag {read.get('etag')} read {read.get('bytes_read')} B")
    out = m.get("output") or {}
    stored_matches_manifest("source preview", str(out.get("s3_uri", "")), str(out.get("sha256", "")))
    x, y = tile_xy(77.6675, 12.935, 14)
    path = f"/api/v1/processing-experiments/{exp_id}/tiles/14/{x}/{y}.png"
    t = c.get(path, headers=owner)
    check("source preview: owner tile is a PNG", t.status_code == 200 and t.content[:8] == b"\x89PNG\r\n\x1a\n",
          f"{t.status_code} {len(t.content)} B")
    check("source preview: guest tile -> 404", c.get(path).status_code == 404)


def panning_burst(c: httpx.Client, owner: dict[str, str], exp_id: str) -> None:
    """T22: a user panning and zooming fires many tiles at once. Through the API against the real
    tiler, every answer must be a tile, an empty tile (204) or a 503 with Retry-After (shed load),
    the tiler must stay within its cgroup limit and keep answering afterwards."""
    from collections import Counter
    from concurrent.futures import ThreadPoolExecutor

    paths = []
    for z in (12, 13, 14, 15):
        x0, y0 = tile_xy(77.6675, 12.935, z)
        paths += [f"/api/v1/processing-experiments/{exp_id}/tiles/{z}/{x0 + dx}/{y0 + dy}.png"
                  for dx in range(-2, 3) for dy in range(-2, 3)]
    t = time.monotonic()
    with ThreadPoolExecutor(max_workers=48) as pool:
        rs = list(pool.map(lambda p: c.get(p, headers=owner, timeout=60), paths * 2))
    seconds = time.monotonic() - t
    codes = Counter(r.status_code for r in rs)
    bad = [r.status_code for r in rs if r.status_code not in (200, 204, 503)
           or (r.status_code == 503 and r.headers.get("retry-after") != "1")]
    check(f"panning burst: {len(rs)} concurrent tiles answered 200/204/503 only", not bad,
          f"{dict(codes)} in {seconds:.1f}s; unexpected {bad[:5]}")
    peak = compose("exec", "-T", "tiler", "sh", "-c", "cat /sys/fs/cgroup/memory.peak 2>/dev/null || echo none",
                   check_rc=False).stdout.strip()
    check("panning burst: tiler peak memory under its 2 GiB limit", peak.isdigit() and int(peak) < 2 * 1024**3,
          f"peak {int(peak) / 1e6:.0f} MB" if peak.isdigit() else peak)
    x, y = tile_xy(77.6675, 12.935, 13)
    after = c.get(f"/api/v1/processing-experiments/{exp_id}/tiles/13/{x}/{y}.png", headers=owner)
    check("panning burst: tiler still answers afterwards", after.status_code == 200, str(after.status_code))


def start_stack() -> None:
    compose("up", "-d", "--build", "--wait", "--quiet-pull", "db", "storage")
    init = compose("run", "--rm", "storage-init", check_rc=False)
    check("storage-init creates bucket and scoped identities", init.returncode == 0, init.stdout.strip()[-160:])
    compose("up", "-d", "--build", "--wait", "--quiet-pull", "api", "tiler")


def main() -> int:
    t0 = time.monotonic()
    try:
        start_stack()
        again = compose("run", "--rm", "storage-init", check_rc=False)
        check("storage-init is idempotent", again.returncode == 0, again.stderr.strip()[-160:])
        storage_permissions()
        tiler_filesystem()
        real_chain()
    finally:
        compose("down", "-v", "--remove-orphans", check_rc=False)
    print(f"storage_check: {len(failures)} failed check(s) in {time.monotonic() - t0:.0f}s")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

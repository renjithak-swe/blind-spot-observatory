"""Stale staging cleanup (T07): find, and with --delete remove, objects that an attempt uploaded
but never published (it lost its lease, failed after upload, or was cancelled).

An object under jobs/<job>/<attempt>/ is stale only if no manifest references that prefix, the
attempt is not RUNNING, and the object is older than --min-age-hours. The worker cannot delete
(storage policy), so this runs as an operator with the storage admin key. Dry run by default. The
bucket is versioned: a delete leaves a recoverable noncurrent version until lifecycle expiry.

    uv run --frozen python scripts/sweep_stale_products.py --project infra [--delete]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime, timedelta

import storage_check as sc

# Worker keys are uuid/uuid/filename; anything else is not ours to touch (and never reaches a shell).
_KEY = re.compile(r"jobs/[0-9a-f-]{36}/[0-9a-f-]{36}/[A-Za-z0-9._-]+")


def stale_keys(min_age: timedelta) -> list[str]:
    q = ("SELECT 'pub ' || regexp_replace(manifest_uri, '^s3://[^/]+/(jobs/[^/]+/[^/]+/).*$', '\\1') "
         "FROM bso.processing_manifest UNION ALL "
         "SELECT 'run jobs/' || processing_job_id || '/' || id || '/' FROM bso.processing_attempt WHERE state = 'RUNNING'")
    db = sc.compose("exec", "-T", "db", "sh", "-c", f'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "{q}"')
    keep = {line[4:] for line in db.stdout.splitlines() if line[:4] in ("pub ", "run ")}
    ls = sc.mc('mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && '
               "mc ls --recursive --json root/bso-products/jobs/")
    if ls.returncode != 0:
        raise SystemExit(f"listing failed: {ls.stderr[-300:]}")
    cutoff = datetime.now(UTC) - min_age
    out = []
    for line in ls.stdout.splitlines():
        obj = json.loads(line)
        key = "jobs/" + obj["key"]
        if not _KEY.fullmatch(key):
            print(f"skip   {key!r} (not a worker attempt key)", file=sys.stderr)
            continue
        prefix = "/".join(key.split("/")[:3]) + "/"
        if prefix not in keep and datetime.fromisoformat(obj["lastModified"]) < cutoff:
            out.append(key)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="compose project, e.g. infra")
    ap.add_argument("--min-age-hours", type=float, default=24.0)
    ap.add_argument("--delete", action="store_true", help="remove them (default: list only)")
    args = ap.parse_args()
    sc.use_project(args.project)
    keys = stale_keys(timedelta(hours=args.min_age_hours))
    for k in keys:
        print(("delete " if args.delete else "stale  ") + k)
    if args.delete and keys:
        rm = sc.mc('mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && '
                   + " && ".join(f"mc rm root/bso-products/{k}" for k in keys))
        if rm.returncode != 0:
            print(rm.stderr[-500:], file=sys.stderr)
            return 1
    print(f"sweep: {len(keys)} stale object(s){' removed' if args.delete else ' (dry run)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

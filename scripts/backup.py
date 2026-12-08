#!/usr/bin/env python3
"""Local backup, isolated restore and recovery drill (owner item 2). See docs/implementation/BACKUP_RESTORE.md.

    backup.py backup  --project P --out DIR      logical DB dump + object copy + manifest, verified
    backup.py restore --backup DIR --project R   restore into an isolated project; gate stays closed
    backup.py drill                              disposable source -> backup -> restore -> reconcile

Consistency: the dump and the authorization digests come from one exported REPEATABLE READ
snapshot. Products are written once under attempt-scoped keys before the manifest that names them
commits, and are never overwritten or deleted, so every object the snapshot references exists when
the bucket is copied afterwards; objects added later are listed as unreferenced. The backup
excludes the data of bso.recovery_state (so a restore starts closed) and of the session tables
(sessions are not restored: everyone signs in again).

What a backup cannot do: restore current consent or withdrawal state. A restored database stays
closed (API 503, worker idle) until `bso.manage reconcile` applies a disclosure export from the
authoritative system. Retention, off-site copies, encryption and key custody are open owner
decisions; this tool writes an unencrypted local directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FILES = ["-f", str(ROOT / "infra/docker-compose.yml")]
ISOLATED = ["-f", str(ROOT / "infra/docker-compose.isolated.yml")]
PROFILES = ["--profile", "storage", "--profile", "tiler"]
BUCKET = "bso-products"
EXCLUDE_DATA = ["bso.recovery_state", "bso.auth_session", "bso.oidc_login_transaction",
                "bso.handoff_draft"]  # 15-minute guest location drafts (M03-S2) are never backed up
# Created by the PostGIS image in every new database; the dump's CREATE EXTENSION statements are
# IF NOT EXISTS, but CREATE SCHEMA topology is not, so a restore would fail on it.
EXCLUDE_SCHEMAS = ["topology", "tiger", "tiger_data"]
# Authorization and disclosure state compared between the snapshot and the restored database.
AUTH_TABLES = ["actor", "actor_identity", "role_grant", "investigation_membership", "reviewer_assignment",
               "investigation", "investigation_evidence_version", "contribution", "consent_record",
               "withdrawal_request", "processing_manifest"]
# Expanded inside the storage-init container from its own environment: the root key never
# appears in this process's arguments or error messages.
ROOT_MC = 'mc alias set root http://storage:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null'
RESTORE_PROJECT = re.compile(r"bso-(restore|drill)-[a-z0-9-]+")


def compose(project: str, *args: str, extra: list[str] | None = None, stdin: bytes | None = None,
            check: bool = True) -> subprocess.CompletedProcess[bytes]:
    cmd = ["docker", "compose", "-p", project, *FILES, *(extra or []), *PROFILES, *args]
    r = subprocess.run(cmd, input=stdin, capture_output=True)
    if check and r.returncode != 0:
        raise SystemExit(f"failed ({r.returncode}): {' '.join(args)}\n{r.stderr.decode()[-1500:]}")
    return r


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def digest_sql() -> str:
    parts = [f"SELECT '{t}', count(*), md5(coalesce(string_agg(t::text, '|' ORDER BY t::text), '')) FROM bso.{t} t"
             for t in AUTH_TABLES]
    refs = (f"SELECT 'ref', manifest_content->'output'->>'s3_uri', manifest_content->'output'->>'sha256' "
            f"FROM bso.processing_manifest WHERE manifest_content->'output'->>'s3_uri' LIKE 's3://{BUCKET}/%' "
            # the manifest file itself: its checksum covers canonical JSON, not the bytes, so existence only
            f"UNION ALL SELECT 'ref', manifest_uri, '' FROM bso.processing_manifest "
            f"WHERE manifest_uri LIKE 's3://{BUCKET}/%'")
    return ";\n".join([*parts, refs, "SELECT 'alembic', version_num, '' FROM public.alembic_version"]) + ";\n"


def parse_state(lines: list[str]) -> dict[str, Any]:
    state: dict[str, Any] = {"tables": {}, "references": {}, "alembic": None}
    for line in lines:
        kind, a, b = line.split("|", 2)
        if kind == "ref":
            state["references"][a] = b
        elif kind == "alembic":
            state["alembic"] = a
        else:
            state["tables"][kind] = {"rows": int(a), "md5": b}
    return state


def snapshot_backup(project: str, dump_path: Path) -> dict[str, Any]:
    """pg_dump and the state digests from one exported snapshot."""
    psql = subprocess.Popen(["docker", "compose", "-p", project, *FILES, "exec", "-T", "db", "psql", "-U", "bso",
                             "-d", "bso", "-At", "-q", "-v", "ON_ERROR_STOP=1"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert psql.stdin and psql.stdout
    try:
        psql.stdin.write("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\nSELECT pg_export_snapshot();\n")
        psql.stdin.flush()
        snap = psql.stdout.readline().strip()
        if not re.fullmatch(r"[0-9A-F-]+", snap):
            raise SystemExit(f"could not export a snapshot: {snap!r}")
        excl = [a for t in EXCLUDE_DATA for a in ("--exclude-table-data", t)]
        excl += [a for sch in EXCLUDE_SCHEMAS for a in ("--exclude-schema", sch)]
        with dump_path.open("wb") as out:
            r = subprocess.run(["docker", "compose", "-p", project, *FILES, "exec", "-T", "db", "pg_dump", "-U", "bso",
                                "-d", "bso", "-Fc", f"--snapshot={snap}", *excl], stdout=out, stderr=subprocess.PIPE)
        if r.returncode != 0:
            raise SystemExit(f"pg_dump failed: {r.stderr.decode()[-800:]}")
        sql = digest_sql()
        psql.stdin.write(sql + "SELECT 'end', '', '';\n")
        psql.stdin.flush()
        lines = []
        while (line := psql.stdout.readline().strip()) != "end||":
            if not line:
                raise SystemExit("psql ended before the digests were read")
            lines.append(line)
        psql.stdin.write("COMMIT;\n")
        psql.stdin.close()
        psql.wait(timeout=30)
    finally:
        if psql.poll() is None:
            psql.kill()
    return parse_state(lines)


def query_state(project: str) -> dict[str, Any]:
    r = compose(project, "exec", "-T", "db", "psql", "-U", "bso", "-d", "bso", "-At", "-q", "-v", "ON_ERROR_STOP=1",
                stdin=digest_sql().encode())
    return parse_state([ln for ln in r.stdout.decode().splitlines() if ln.strip()])


def copy_objects(project: str, direction: str, local: Path, extra: list[str] | None = None) -> None:
    """mirror the products bucket to (`out`) or from (`in`) a host directory, as the host user."""
    local.mkdir(parents=True, exist_ok=True)
    src, dst = (f"root/{BUCKET}", f"/backup/{BUCKET}") if direction == "out" else (f"/backup/{BUCKET}", f"root/{BUCKET}")
    compose(project, "run", "--rm", "--no-deps", "-T", "--user", f"{os.getuid()}:{os.getgid()}",
            "-e", "MC_CONFIG_DIR=/tmp/mc", "-v", f"{local}:/backup", "--entrypoint", "sh", "storage-init", "-c",
            f"{ROOT_MC} && mc mirror --quiet --overwrite {src} {dst}", extra=extra)


def list_objects(base: Path) -> dict[str, dict[str, Any]]:
    root = base / BUCKET
    return {f"s3://{BUCKET}/{p.relative_to(root).as_posix()}": {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in sorted(root.rglob("*")) if p.is_file()}


def _resolves(objects: dict[str, dict[str, Any]], uri: str, sha: str) -> bool:
    return uri in objects and (sha == "" or objects[uri]["sha256"] == sha)


def _head_revision() -> str:
    r = subprocess.run(["uv", "run", "--frozen", "alembic", "heads"], cwd=ROOT / "apps/api",
                       capture_output=True, text=True, check=True)
    return r.stdout.split()[0]


def cmd_backup(project: str, out: Path) -> dict[str, Any]:
    t0 = time.monotonic()
    out.mkdir(parents=True, exist_ok=False)
    state = snapshot_backup(project, out / "db.dump")
    copy_objects(project, "out", out / "objects")
    objects = list_objects(out / "objects")
    missing = [u for u, sha in state["references"].items() if not _resolves(objects, u, sha)]
    manifest = {
        "kind": "bso-backup", "version": 1, "created_at": datetime.now(UTC).isoformat(), "source_project": project,
        "alembic_version": state["alembic"],
        "database": {"file": "db.dump", "format": "pg_dump custom", "sha256": sha256_file(out / "db.dump"),
                     "bytes": (out / "db.dump").stat().st_size, "excluded_table_data": EXCLUDE_DATA,
                     "excluded_schemas": EXCLUDE_SCHEMAS},
        "state": state,
        "objects": objects,
        "unreferenced_objects": sorted(set(objects) - set(state["references"])),
        "seconds": round(time.monotonic() - t0, 1),
        "not_included": "consent/withdrawal state after this snapshot; sessions; recovery gate; encryption",
    }
    (out / "backup-manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    if missing:
        raise SystemExit(f"backup INCOMPLETE: referenced objects missing or changed: {missing}")
    print(f"backup: {out} ({len(objects)} objects, {len(state['references'])} referenced, "
          f"alembic {state['alembic']}, {manifest['seconds']} s)")
    return manifest


def cmd_restore(backup: Path, project: str) -> dict[str, Any]:
    """Restore into a fresh isolated project and verify. Leaves the gate closed."""
    if not RESTORE_PROJECT.fullmatch(project):
        raise SystemExit(f"refusing to restore into {project!r}: use a fresh bso-restore-* project")
    vols = subprocess.run(["docker", "volume", "ls", "-q", "--filter", f"label=com.docker.compose.project={project}"],
                          capture_output=True, text=True, check=True).stdout.split()
    if vols:
        raise SystemExit(f"refusing to restore into {project!r}: it already has volumes {vols}")
    manifest = json.loads((backup / "backup-manifest.json").read_text())
    checks: dict[str, bool] = {}
    checks["dump checksum"] = sha256_file(backup / manifest["database"]["file"]) == manifest["database"]["sha256"]
    checks["backup objects checksums"] = list_objects(backup / "objects") == manifest["objects"]
    if not all(checks.values()):
        raise SystemExit(f"backup corrupted, not restoring: {checks}")
    t0 = time.monotonic()
    compose(project, "up", "-d", "--wait", "--quiet-pull", "db", "storage", extra=ISOLATED)
    r = compose(project, "exec", "-T", "db", "pg_restore", "-U", "bso", "-d", "bso", "--exit-on-error", "--no-owner",
                stdin=(backup / manifest["database"]["file"]).read_bytes(), check=False, extra=ISOLATED)
    if r.returncode != 0:
        raise SystemExit(f"pg_restore failed; nothing further done:\n{r.stderr.decode()[-1500:]}")
    compose(project, "run", "--rm", "migrate", extra=ISOLATED)  # a backup from an older revision is brought up
    # After migrations: an older backup migrated past 0024 would otherwise get an open gate row.
    compose(project, "run", "--rm", "--no-deps", "-T", "api", "python", "-m", "bso.manage", "close-gate",
            f"backup {manifest['created_at']}", manifest["created_at"], extra=ISOLATED)
    compose(project, "run", "--rm", "storage-init", extra=ISOLATED)
    copy_objects(project, "in", backup / "objects", extra=ISOLATED)
    restored_db = time.monotonic() - t0
    with tempfile.TemporaryDirectory() as tmp:
        copy_objects(project, "out", Path(tmp), extra=ISOLATED)
        restored_objects = list_objects(Path(tmp))
    state = query_state(project)
    checks["restored objects match backup checksums"] = restored_objects == manifest["objects"]
    checks["the restored references equal the backup's"] = state["references"] == manifest["state"]["references"]
    checks["every reference resolves to an object (with its sha256 where recorded)"] = all(
        _resolves(restored_objects, u, sha) for u, sha in state["references"].items())
    checks["authorization and disclosure state equals the snapshot"] = state["tables"] == manifest["state"]["tables"]
    checks["alembic at head after restore"] = state["alembic"] == _head_revision()
    gate = compose(project, "exec", "-T", "db", "psql", "-U", "bso", "-d", "bso", "-At", "-c",
                   "SELECT serving FROM bso.recovery_state WHERE id = 1", extra=ISOLATED).stdout.decode().strip()
    checks["recovery gate closed"] = gate == "f"
    result = {"checks": checks, "restore_seconds": round(restored_db, 1),
              "verified_seconds": round(time.monotonic() - t0, 1), "objects": len(restored_objects),
              "references": len(state["references"]), "alembic": state["alembic"]}
    for name, ok in checks.items():
        print(f"{'ok  ' if ok else 'FAIL'} {name}")
    print(f"restore: {result['restore_seconds']} s to a closed, migrated database with objects; "
          f"{result['verified_seconds']} s including verification")
    return result


def drill() -> int:
    """Disposable source with a real NDVI product and consented contributions -> backup -> a
    withdrawal after the backup -> source lost -> isolated restore (gate closed) -> reconcile."""
    import httpx

    sys.path.insert(0, str(ROOT / "scripts"))
    import storage_check as sc

    src, dst = "bso-drill-src", "bso-drill-restore"
    for p in (src, dst):  # leftovers from an interrupted drill (disposable projects only)
        compose(p, "down", "-v", "--remove-orphans", extra=ISOLATED, check=False)
    t0 = time.monotonic()
    work = Path(tempfile.mkdtemp(prefix="bso-drill-"))
    timings: dict[str, float] = {}
    try:
        sc.use_project(src)
        sc.start_stack()
        ids = sc.real_chain()
        if not ids:
            return 1
        sc.check("source: a real product exists to back up", bool(ids.get("tile_path")))
        c = httpx.Client(base_url=sc.API, timeout=60)
        owner = sc.token(c, "storagecheck-owner")
        consent = {"permitted_purposes": ["research"], "permitted_audiences": ["investigation"],
                   "consent_text_version": "v1"}
        contrib = []
        for text_ in ("withdrawn after the backup", "kept"):
            r = c.post("/api/v1/contributions", headers=owner, json={
                "investigation_id": ids["investigation_id"], "contribution_type": "OBSERVATION",
                "epistemic_class": "SITUATED", "content": {"text": text_}, "consent": consent})
            sc.check(f"source: contribution '{text_}'", r.status_code == 201, r.text[:160])
            contrib.append(r.json()["contribution_id"])
        t = time.monotonic()
        cmd_backup(src, work / "backup")
        timings["backup_seconds"] = round(time.monotonic() - t, 1)
        r = c.post(f"/api/v1/contributions/{contrib[0]}/withdrawal", headers=owner,
                   json={"reason_category": "CONSENT_WITHDRAWN", "notes": "synthetic drill"})
        sc.check("source: withdrawal requested after the backup", r.status_code == 201, r.text[:160])
        export = compose(src, "exec", "-T", "api", "python", "-m", "bso.manage", "export-disclosure").stdout
        compose(src, "down", "-v", "--remove-orphans")  # the incident: the source is gone
        t = time.monotonic()
        res = cmd_restore(work / "backup", dst)
        for name, ok in res["checks"].items():
            sc.check(f"restore: {name}", ok)
        sc.use_project(dst)
        compose(dst, "up", "-d", "--wait", "--quiet-pull", "api", "tiler", extra=ISOLATED)
        timings["restore_to_closed_gate_seconds"] = res["restore_seconds"]
        h = c.get("/health").json()
        sc.check("restored: /health reports the gate closed", h.get("recovery_gate") == "closed", str(h))
        sc.check("restored: guest list -> 503 before reconciliation", c.get("/api/v1/investigations").status_code == 503)
        sc.check("restored: owner tile -> 503 before reconciliation",
                 c.get(ids["tile_path"], headers=owner).status_code == 503)
        r = compose(dst, "exec", "-T", "api", "python", "-m", "bso.manage", "reconcile", stdin=export, extra=ISOLATED,
                    check=False)
        sc.check("reconcile with the authoritative export", r.returncode == 0, r.stdout.decode()[-300:])
        timings["restore_to_serving_seconds"] = round(time.monotonic() - t, 1)
        recovery_cache = 6  # the API caches the gate for 5 s
        time.sleep(recovery_cache)
        owner = sc.token(c, "storagecheck-owner")  # the same actor (iss, sub) as before the backup
        tile = c.get(ids["tile_path"], headers=owner)
        sc.check("restored: owner tile -> 200 PNG (restored object, read-only tiler key)",
                 tile.status_code == 200 and tile.content[:4] == b"\x89PNG", f"{tile.status_code}")
        status = compose(dst, "exec", "-T", "db", "psql", "-U", "bso", "-d", "bso", "-At", "-c",
                         f"SELECT c.status, count(w.id) FROM bso.contribution c LEFT JOIN bso.withdrawal_request w "
                         f"ON w.contribution_id = c.id WHERE c.id = '{contrib[0]}' GROUP BY c.status",
                         extra=ISOLATED).stdout.decode().strip()
        sc.check("restored: the post-backup withdrawal is honoured", status == "WITHDRAWAL_REQUESTED|1", status)
        kept = c.get(f"/api/v1/contributions/{contrib[1]}", headers=owner)
        sc.check("restored: the other contribution is served", kept.status_code == 200, f"{kept.status_code}")
    finally:
        for p in (src, dst):
            compose(p, "down", "-v", "--remove-orphans", extra=ISOLATED, check=False)
        size = sum(f.stat().st_size for f in work.rglob("*") if f.is_file())
        if sc.failures:  # keep the backup: `backup.py restore` can retry without a new source run
            print(f"drill: backup kept at {work / 'backup'} for a restore retry")
        else:
            subprocess.run(["rm", "-rf", str(work)], check=False)
    timings["total_seconds"] = round(time.monotonic() - t0, 1)
    print(f"drill: {json.dumps(timings)}; backup size {size / 1e6:.1f} MB")
    print(f"drill: {len(sc.failures)} failed check(s)")
    return 1 if sc.failures else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--project", default="infra")
    b.add_argument("--out", type=Path, required=True)
    r = sub.add_parser("restore")
    r.add_argument("--backup", type=Path, required=True)
    r.add_argument("--project", default="bso-restore-local")
    sub.add_parser("drill")
    a = ap.parse_args()
    if a.cmd == "backup":
        cmd_backup(a.project, a.out.resolve())
    elif a.cmd == "restore":
        res = cmd_restore(a.backup.resolve(), a.project)
        sys.exit(0 if all(res["checks"].values()) else 1)
    else:
        sys.exit(drill())

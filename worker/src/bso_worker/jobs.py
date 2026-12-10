"""Job execution engine (M02-S5): at-least-once over the Postgres queue.

One run of `run_once`:
  1. claim a ready job (try_claim: atomic, SKIP LOCKED, new lease generation, new attempt row);
  2. renew the lease on its own connection while the operation runs; stop when the lease is lost,
     when the database is unreachable for longer than the lease (it may have expired), or when a
     cancel is requested;
  3. run the operation in a child process with memory, CPU, file-size and wall-clock limits and a
     per-attempt temporary directory (always removed);
  4. upload the output and manifest under jobs/<job>/<attempt>/ (unique per attempt: a stale
     attempt can never overwrite another's objects), checking size and sha256;
  5. publish under the fence (manifest.publish_manifest): a stale worker publishes nothing.
Failures are recorded under the same fence; retryable ones wait with exponential backoff until
max_attempts, then the job fails. A worker that dies mid-run leaves an expiring lease: the next
claim marks its attempt ABANDONED and retries the job.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import os
import shutil
import signal
import sys
import tempfile
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import asyncpg

from bso_worker.claim import (
    ClaimResult,
    mark_attempt_failed,
    mark_cancelled,
    renew_lease,
    try_claim,
)
from bso_worker.errors import OperationError
from bso_worker.manifest import CancelRequested, StaleLease, build_manifest, publish_manifest

log = logging.getLogger(__name__)

# What a lost or broken database connection raises (a terminated pooled connection can surface
# as InternalClientError mid-transaction). Treated as "database unavailable", never as a crash.
DB_ERRORS: tuple[type[BaseException], ...] = (
    OSError, asyncpg.PostgresError, asyncpg.InterfaceError, asyncpg.InternalClientError)
RENEW_ERRORS: tuple[type[BaseException], ...] = (*DB_ERRORS, TimeoutError)  # a renewal may also hang

# Production registry: only operations that really run. Tests pass their own registry.
OPERATIONS: Mapping[tuple[str, str], str] = {("sentinel2_ndvi", "1.0.0"): "bso_worker.ops:sentinel2_ndvi",
                                              ("source_preview", "1.0.0"): "bso_worker.ops:source_preview",
                                              ("sentinel2_ndvi", "2.0.0"): "bso_worker.ops:sentinel2_ndvi_v2",
                                              ("landsat_ndvi", "1.0.0"): "bso_worker.ops:landsat_ndvi",
                                              ("missingness", "1.0.0"): "bso_worker.ops:missingness",
                                              ("ndvi_difference", "1.0.0"): "bso_worker.ops:ndvi_difference",
                                              ("replay", "1.0.0"): "bso_worker.ops:replay"}
# Operations over earlier published products: the parent (which holds storage credentials) copies
# each input product into the attempt directory and checks its sha256; the child reads local files.
STAGED_INPUT_OPERATIONS = frozenset({("ndvi_difference", "1.0.0")})


def _op_key(manifest: dict[str, Any]) -> tuple[str, str]:
    return (str(manifest["operation"]["name"]), str(manifest["operation"]["version"]))


async def _replay_of(conn: asyncpg.Connection, experiment_id: uuid.UUID) -> dict[str, Any]:
    """The published manifest of the experiment a replay re-runs (its parent)."""
    row = await conn.fetchrow("""
        SELECT pm.id, pm.manifest_content FROM bso.processing_experiment rx
        JOIN bso.processing_job pj ON pj.experiment_id = rx.parent_experiment_id AND pj.status = 'SUCCEEDED'
        JOIN bso.processing_manifest pm ON pm.id = pj.result_manifest_id
        WHERE rx.id = $1 ORDER BY pm.published_at DESC LIMIT 1
    """, experiment_id)
    if row is None:
        raise OperationError("REPLAY_NOTHING_PUBLISHED", "the replayed experiment has no published result", retryable=False)
    content = row["manifest_content"]
    return {"manifest_id": str(row["id"]), "manifest": json.loads(content) if isinstance(content, str) else dict(content)}


async def _stage_products(spec: dict[str, Any], storage: Storage, workdir: Path, limits: Limits) -> None:
    for n, inp in enumerate(spec["inputs"]):
        product = inp.get("product")
        if not product:
            raise OperationError("INPUT_NOT_A_PRODUCT", f"input {inp['version_id']} has no published product",
                                 retryable=False)
        name = f"input_{n}.tif"
        await storage.get(str(product["s3_uri"]), workdir / name, str(product["sha256"]), limits.max_download_bytes)
        inp["staged"] = name


@dataclass(frozen=True)
class Limits:
    lease_seconds: int = 120
    heartbeat_seconds: float = 30
    wall_seconds: float = 1800
    memory_bytes: int = 3 * 1024**3
    cpu_seconds: int = 1800
    output_bytes: int = 1024**3  # RLIMIT_FSIZE: no file the child writes may exceed this
    max_download_bytes: int = 400 * 1024**2
    retry_base_seconds: int = 30
    retry_max_seconds: int = 1800
    tmp_root: str | None = None
    allowed_hosts: list[str] = field(default_factory=list)


class StorageError(Exception):
    """Upload failed or could not be verified. Retryable: a new attempt writes to a new path."""


class Storage(Protocol):
    async def put(self, local: Path, key: str, sha256: str, size: int) -> str: ...

    async def get(self, uri: str, dest: Path, sha256: str, max_bytes: int) -> None: ...


class S3Storage:
    def __init__(self, *, endpoint_url: str, access_key: str, secret_key: str, bucket: str, region: str) -> None:
        self._cfg = dict(endpoint_url=endpoint_url, access_key=access_key, secret_key=secret_key, region=region)
        self.bucket = bucket

    async def get(self, uri: str, dest: Path, sha256: str, max_bytes: int) -> None:
        """Stage a published product for a later operation: only from this bucket, bounded, and
        only if its bytes still hash to what its manifest recorded."""
        import aioboto3

        prefix = f"s3://{self.bucket}/"
        if not uri.startswith(prefix):
            raise OperationError("INPUT_NOT_FETCHABLE", "input product is not in the products bucket", retryable=False)
        session = aioboto3.Session(aws_access_key_id=self._cfg["access_key"],
                                   aws_secret_access_key=self._cfg["secret_key"], region_name=self._cfg["region"])
        digest, size = hashlib.sha256(), 0
        try:
            async with session.client("s3", endpoint_url=self._cfg["endpoint_url"],
                                      use_ssl=self._cfg["endpoint_url"].startswith("https")) as s3:
                obj = await s3.get_object(Bucket=self.bucket, Key=uri.removeprefix(prefix))
                with dest.open("wb") as fh:
                    async for chunk in obj["Body"].iter_chunks(1 << 20):
                        size += len(chunk)
                        if size > max_bytes:
                            raise OperationError("INPUT_TOO_LARGE", "input product exceeds the download budget",
                                                 retryable=False)
                        digest.update(chunk)
                        fh.write(chunk)
        except OperationError:
            raise
        except Exception as exc:  # botocore raises many types; all mean "not staged"
            raise StorageError(f"staging {uri} failed: {type(exc).__name__}") from exc
        if digest.hexdigest() != sha256:
            raise OperationError("INPUT_CHECKSUM_MISMATCH", "stored product no longer matches its manifest",
                                 retryable=False)

    async def put(self, local: Path, key: str, sha256: str, size: int) -> str:
        import aioboto3

        session = aioboto3.Session(aws_access_key_id=self._cfg["access_key"],
                                   aws_secret_access_key=self._cfg["secret_key"], region_name=self._cfg["region"])
        try:
            async with session.client("s3", endpoint_url=self._cfg["endpoint_url"],
                                      use_ssl=self._cfg["endpoint_url"].startswith("https")) as s3:
                with local.open("rb") as fh:
                    # If-None-Match: a published object is never replaced (invariant 4); a second put of
                    # the same attempt-scoped key fails instead of overwriting. Single PUT: outputs are
                    # capped well below the 5 GiB single-request limit (RLIMIT_FSIZE 1 GiB).
                    await s3.put_object(Bucket=self.bucket, Key=key, Body=fh, ContentLength=size,
                                        IfNoneMatch="*", Metadata={"sha256": sha256})
                head = await s3.head_object(Bucket=self.bucket, Key=key)
        except Exception as exc:  # botocore raises many types; all mean "not stored"
            raise StorageError(f"upload of {key} failed: {type(exc).__name__}") from exc
        if head.get("ContentLength") != size or head.get("Metadata", {}).get("sha256") != sha256:
            raise StorageError(f"upload of {key} could not be verified")
        return f"s3://{self.bucket}/{key}"


def _sha256(path: Path) -> tuple[str, int]:
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def backoff_seconds(attempt_number: int, limits: Limits) -> int:
    return int(min(limits.retry_max_seconds, limits.retry_base_seconds * 2 ** (attempt_number - 1)))


async def _spec(conn: asyncpg.Connection, claim: ClaimResult, limits: Limits) -> dict[str, Any]:
    """Everything the operation needs, read from the database (the child has no DB access)."""
    rows = await conn.fetch("""
        SELECT i.evidence_version_id, i.input_role, i.input_order,
               s.metadata->>'id' AS item_id,
               COALESCE(s.metadata->'properties'->>'s2:processing_baseline',
                        s.metadata->>'s2:processing_baseline') AS processing_baseline,
               COALESCE((SELECT jsonb_object_agg(a.asset_key, a.canonical_href)
                         FROM bso.evidence_asset a
                         WHERE a.evidence_version_id = i.evidence_version_id AND a.canonical_href IS NOT NULL),
                        '{}'::jsonb) AS assets,
               -- each asset's declared first raster band (scale, offset, nodata): calibration input (M05)
               (SELECT pm.manifest_content->'output' FROM bso.derived_product dp
                  JOIN bso.processing_manifest pm ON pm.id = dp.processing_manifest_id
                 WHERE dp.evidence_version_id = i.evidence_version_id) AS product,
               (SELECT a.acquisition_start::text FROM bso.derived_from_link d
                  JOIN bso.evidence_version sv ON sv.id = d.source_evidence_version_id
                  JOIN bso.acquisition a ON a.id = sv.acquisition_id
                 WHERE d.derived_evidence_version_id = i.evidence_version_id LIMIT 1) AS source_acquired_at,
               (SELECT ST_AsGeoJSON(a.footprint) FROM bso.evidence_version v
                  JOIN bso.acquisition a ON a.id = v.acquisition_id
                 WHERE v.id = i.evidence_version_id) AS footprint,
               (SELECT a.acquisition_start::text FROM bso.evidence_version v
                  JOIN bso.acquisition a ON a.id = v.acquisition_id
                 WHERE v.id = i.evidence_version_id) AS acquired_at,
               COALESCE((SELECT jsonb_object_agg(e.key, e.value->'raster:bands'->0)
                         FROM jsonb_each(COALESCE(s.metadata->'assets', '{}'::jsonb)) e
                         WHERE jsonb_typeof(e.value->'raster:bands') = 'array'),
                        '{}'::jsonb) AS representation
        FROM bso.processing_experiment_input i
        JOIN bso.evidence_version v ON v.id = i.evidence_version_id
        LEFT JOIN bso.catalogue_item_snapshot s ON s.id = v.source_snapshot_id
        WHERE i.experiment_id = $1
        ORDER BY i.input_order, i.evidence_version_id
    """, claim.experiment_id)
    aoi = None
    if claim.aoi_version_id is not None:
        aoi_text = await conn.fetchval("SELECT ST_AsGeoJSON(geometry) FROM bso.area_of_interest WHERE id = $1",
                                       claim.aoi_version_id)
        aoi = json.loads(aoi_text) if aoi_text else None
    return {
        "operation": {"name": claim.operation_name, "version": claim.operation_version},
        "parameters": claim.parameter_set,
        "inputs": [{"version_id": str(r["evidence_version_id"]), "role": r["input_role"], "order": r["input_order"],
                    "processing_baseline": r["processing_baseline"], "item_id": r["item_id"],
                    "assets": json.loads(r["assets"]) if isinstance(r["assets"], str) else dict(r["assets"]),
                    "representation": json.loads(r["representation"]) if isinstance(r["representation"], str)
                    else dict(r["representation"]),
                    "product": json.loads(r["product"]) if isinstance(r["product"], str) else r["product"],
                    "source_acquired_at": r["source_acquired_at"],
                    "footprint": json.loads(r["footprint"]) if r["footprint"] else None,
                    "acquired_at": r["acquired_at"]}
                   for r in rows],
        "aoi": aoi,
        "allowed_hosts": limits.allowed_hosts,
        "max_download_bytes": limits.max_download_bytes,
    }


def _kill_group(proc: asyncio.subprocess.Process) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(proc.pid, signal.SIGKILL)  # the child and anything it started


async def _run_child(target: str, spec: dict[str, Any], workdir: Path, limits: Limits) -> dict[str, Any]:
    spec_path = workdir / "spec.json"
    spec_path.write_text(json.dumps(spec))
    # Minimal environment: no database or storage credentials reach the operation. The child sets
    # its own resource limits first thing (runner.main): preexec_fn is unsafe with threads.
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(workdir), "TMPDIR": str(workdir),
           "PYTHONPATH": os.pathsep.join(p for p in sys.path if p),
           "BSO_CHILD_LIMITS": json.dumps({"as": limits.memory_bytes, "cpu": limits.cpu_seconds,
                                           "fsize": limits.output_bytes})}
    with (workdir / "stderr.log").open("wb") as err:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "bso_worker.runner", target, str(spec_path), cwd=workdir, env=env,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=err,
            start_new_session=True)
    try:
        await asyncio.wait_for(proc.wait(), limits.wall_seconds)
    except TimeoutError as exc:
        _kill_group(proc)
        await proc.wait()
        raise OperationError("TIME_LIMIT", f"operation ran longer than {limits.wall_seconds:g} s",
                             retryable=False) from exc
    except asyncio.CancelledError:
        _kill_group(proc)  # lease lost, cancel requested or worker stopping: nothing may keep running
        await proc.wait()
        raise
    result_path = workdir / "result.json"
    try:
        result: dict[str, Any] = json.loads(result_path.read_text()) if result_path.exists() else {}
    except json.JSONDecodeError:
        result = {}  # killed while writing its result
    if result.get("ok"):
        return result
    if result:
        raise OperationError(result["code"], result["message"], retryable=bool(result["retryable"]))
    with (workdir / "stderr.log").open("rb") as fh:
        fh.seek(max(0, fh.seek(0, os.SEEK_END) - 500))
        tail = fh.read().decode(errors="replace")
    if proc.returncode in (-signal.SIGKILL, -signal.SIGXCPU, -signal.SIGXFSZ) or "MemoryError" in tail:
        raise OperationError("RESOURCE_LIMIT", f"operation killed (exit {proc.returncode})", retryable=False)
    raise OperationError("OPERATION_CRASHED", f"exit {proc.returncode}: {tail}", retryable=False)


async def _heartbeat(pool: asyncpg.Pool, claim: ClaimResult, limits: Limits, stop: asyncio.Event,
                     why: dict[str, str]) -> None:
    last_ok = time.monotonic()
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), limits.heartbeat_seconds)
            return
        except TimeoutError:
            pass
        try:
            async with asyncio.timeout(limits.heartbeat_seconds), pool.acquire() as conn:  # never hang
                status = await renew_lease(conn, claim.job_id, claim.lease_generation, claim.attempt_id,
                                           lease_seconds=limits.lease_seconds)
        except RENEW_ERRORS as exc:
            log.warning("job %s: lease renewal failed (%s)", claim.job_id, type(exc).__name__)
            if time.monotonic() - last_ok >= limits.lease_seconds - limits.heartbeat_seconds:
                why["stop"] = "LOST"  # the lease may have expired: another worker may own the job
                stop.set()
            continue
        if status is None:
            why["stop"] = "LOST"
            stop.set()
        elif status == "CANCEL_REQUESTED":
            why["stop"] = "CANCEL"
            stop.set()
        else:
            last_ok = time.monotonic()


async def run_once(pool: asyncpg.Pool, worker_id: str, storage: Storage, *,
                   operations: Mapping[tuple[str, str], str] = OPERATIONS, limits: Limits = Limits()) -> str | None:
    """Claim and run one job. Returns None when nothing was ready, else the outcome:
    SUCCEEDED, FAILED (recorded, retry or final), CANCELLED, LOST (lease lost: nothing written)."""
    async with pool.acquire() as conn:
        claim = await try_claim(conn, worker_id, lease_seconds=limits.lease_seconds)
    if claim is None:
        return None
    log.info("job %s attempt %d (gen %d) claimed", claim.job_id, claim.attempt_number, claim.lease_generation)
    workdir = Path(tempfile.mkdtemp(prefix=f"bso-{claim.job_id}-{claim.attempt_number}-", dir=limits.tmp_root))
    stop = asyncio.Event()
    why: dict[str, str] = {}
    heartbeat = asyncio.create_task(_heartbeat(pool, claim, limits, stop, why))
    try:
        return await _attempt(pool, claim, storage, operations, limits, workdir, stop, why)
    finally:
        stop.set()
        await heartbeat
        shutil.rmtree(workdir, ignore_errors=True)


def _software() -> dict[str, str]:
    from importlib.metadata import PackageNotFoundError, version

    found = {"python": sys.version.split()[0]}
    for package in ("bso-worker", "rasterio", "numpy"):
        with contextlib.suppress(PackageNotFoundError):
            found[package] = version(package)
    return found


def _connection_lost(exc: BaseException) -> bool:
    return isinstance(exc, (OSError, asyncpg.InterfaceError, asyncpg.InternalClientError,
                            asyncpg.PostgresConnectionError, TimeoutError))


async def _attempt(pool: asyncpg.Pool, claim: ClaimResult, storage: Storage,
                   operations: Mapping[tuple[str, str], str], limits: Limits, workdir: Path,
                   stop: asyncio.Event, why: dict[str, str]) -> str:
    work: asyncio.Future[dict[str, Any]] | None = None
    try:
        target = operations.get((claim.operation_name, claim.operation_version))
        if target is None:
            raise OperationError("UNKNOWN_OPERATION", f"{claim.operation_name} {claim.operation_version}",
                                 retryable=False)
        async with pool.acquire() as conn:
            spec = await _spec(conn, claim, limits)
            if claim.operation_name == "replay":
                spec["replay"] = await _replay_of(conn, claim.experiment_id)
        if (claim.operation_name, claim.operation_version) in STAGED_INPUT_OPERATIONS or (
                "replay" in spec and _op_key(spec["replay"]["manifest"]) in STAGED_INPUT_OPERATIONS):
            await _stage_products(spec, storage, workdir, limits)
        if "replay" in spec:  # the stored original, to compare against; checked by its sha256
            out = spec["replay"]["manifest"]["output"]
            await storage.get(str(out["s3_uri"]), workdir / "original.tif", str(out["sha256"]), limits.max_download_bytes)
            spec["replay"]["staged_original"] = "original.tif"
        work = asyncio.ensure_future(_run_child(target, spec, workdir, limits))
        stopped = asyncio.ensure_future(stop.wait())
        await asyncio.wait({work, stopped}, return_when=asyncio.FIRST_COMPLETED)
        stopped.cancel()
        if not work.done():
            return await _stopped(pool, claim, why)  # the finally below kills the child
        result = work.result()

        output = (workdir / str(result["path"])).resolve()
        if output.parent != workdir.resolve() or not output.is_file():
            raise OperationError("OUTPUT_INVALID", "operation output is not a file in its directory", retryable=False)
        sha, size = _sha256(output)
        prefix = f"jobs/{claim.job_id}/{claim.attempt_id}"
        output_uri = await storage.put(output, f"{prefix}/output.tif", sha, size)
        manifest = build_manifest(
            operation_name=claim.operation_name, operation_version=claim.operation_version,
            parameters=claim.parameter_set, input_version_ids=[uuid.UUID(i["version_id"]) for i in spec["inputs"]],
            output_s3_uri=output_uri, output_checksum=sha, output_crs=str(result["crs"]),
            output_shape=(int(result["shape"][0]), int(result["shape"][1])), output_bytes=size,
            worker_id=claim.worker_id, job_id=claim.job_id, attempt_id=claim.attempt_id,
            aoi_version_id=claim.aoi_version_id, input_details=list(result.get("input_details") or []),
            software={**_software(), **dict(result.get("software") or {})}, method=result.get("method"))
        manifest_path = workdir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, sort_keys=True))
        msha, msize = _sha256(manifest_path)
        manifest_uri = await storage.put(manifest_path, f"{prefix}/manifest.json", msha, msize)
        if stop.is_set():
            return await _stopped(pool, claim, why)
        try:
            async with pool.acquire() as conn:
                await publish_manifest(conn, job_id=claim.job_id, attempt_id=claim.attempt_id,
                                       lease_generation=claim.lease_generation,
                                       investigation_id=claim.investigation_id, manifest=manifest,
                                       manifest_uri=manifest_uri)
        except asyncpg.PostgresError as exc:
            if _connection_lost(exc):
                raise  # database unavailable: the lease expires and another attempt retries
            # Deterministic (constraint, data): the transaction rolled back; record why, do not retry.
            return await _fail(pool, claim, "PUBLICATION_ERROR", f"{type(exc).__name__}: {exc}", False, limits)
        log.info("job %s published by attempt %d", claim.job_id, claim.attempt_number)
        return "SUCCEEDED"
    except CancelRequested:
        why["stop"] = "CANCEL"
        return await _stopped(pool, claim, why)
    except StaleLease:
        log.warning("job %s: lease lost before publication; nothing published", claim.job_id)
        return "LOST"
    except OperationError as exc:
        return await _fail(pool, claim, exc.code, str(exc), exc.retryable, limits)
    except StorageError as exc:
        return await _fail(pool, claim, "STORAGE_ERROR", str(exc), True, limits)
    finally:
        if work is not None and not work.done():  # stopped, failed or the worker itself is stopping
            work.cancel()
            await asyncio.gather(work, return_exceptions=True)


async def _stopped(pool: asyncpg.Pool, claim: ClaimResult, why: dict[str, str]) -> str:
    if why.get("stop") == "CANCEL":
        async with pool.acquire() as conn:
            if await mark_cancelled(conn, claim.job_id, claim.attempt_id, claim.lease_generation):
                return "CANCELLED"
    return "LOST"


async def _fail(pool: asyncpg.Pool, claim: ClaimResult, code: str, message: str, retryable: bool,
                limits: Limits) -> str:
    log.warning("job %s attempt %d failed: %s (%s)", claim.job_id, claim.attempt_number, code,
                "retryable" if retryable else "final")
    async with pool.acquire() as conn:
        recorded = await mark_attempt_failed(conn, claim.job_id, claim.attempt_id, claim.lease_generation, code,
                                             message, retryable, backoff_seconds(claim.attempt_number, limits))
    return "FAILED" if recorded else "LOST"

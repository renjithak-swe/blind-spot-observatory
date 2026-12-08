"""M02-S5 worker reliability against the real test database: claims, leases, fencing, retries,
cancellation, recovery, resource limits, temp cleanup, artifact integrity, publication.

Storage is a local double with fault injection (the S3 path is S3Storage); database faults are
real (terminated backends, failing constraints) or an unreachable-database stand-in where noted.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import asyncpg
import pytest
from bso_worker import jobs
from bso_worker.claim import mark_attempt_failed, renew_lease, try_claim
from bso_worker.config import settings
from bso_worker.jobs import Limits, StorageError, run_once
from bso_worker.manifest import StaleLease, build_manifest, publish_manifest

DSN = settings.database_url
OPS = {(name, "1"): f"s5_ops:{name}"
       for name in ("ok", "flaky", "broken", "sleepy", "hog_memory", "write_huge", "escape", "environment")}


class LocalStorage:
    """Object storage double. `fail(key)` True: write half the bytes, then fail (partial upload)."""

    def __init__(self, root: Path, fail: Callable[[str], bool] | None = None) -> None:
        self.root, self.fail, self.keys = root, fail, []

    async def put(self, local: Path, key: str, sha256: str, size: int) -> str:
        dest = self.root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = local.read_bytes()
        if self.fail and self.fail(key):
            dest.write_bytes(data[: len(data) // 2])
            raise StorageError(f"connection reset during upload of {key}")
        dest.write_bytes(data)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != sha256 or dest.stat().st_size != size:
            raise StorageError("stored object does not match")
        self.keys.append(key)
        return f"s3://bso-products/{key}"


@dataclass
class Job:
    id: uuid.UUID
    experiment_id: uuid.UUID
    investigation_id: uuid.UUID
    input_version_id: uuid.UUID


@pytest.fixture
async def pool() -> AsyncIterator[asyncpg.Pool]:
    p = await asyncpg.create_pool(DSN, min_size=1, max_size=8, server_settings={"application_name": "bso-s5-test"})
    yield p
    await p.close()


@pytest.fixture
async def seed(pool: asyncpg.Pool) -> AsyncIterator[Callable[..., Any]]:
    made: list[uuid.UUID] = []

    async def make(op: str = "ok", *, max_attempts: int = 3, params: dict[str, Any] | None = None,
                   version: str = "1") -> Job:
        tag = uuid.uuid4().hex[:8]
        async with pool.acquire() as c, c.transaction():
            inv = await c.fetchval("INSERT INTO bso.investigation (slug, title) VALUES ($1, 's5') RETURNING id",
                                   f"s5-{tag}")
            ev = await c.fetchval("""INSERT INTO bso.evidence (title, evidence_kind, epistemic_class)
                                     VALUES ('s5 input', 'SOURCE_OBSERVATION', 'EMPIRICAL') RETURNING id""")
            ver = await c.fetchval("INSERT INTO bso.evidence_version (evidence_id, version_number) "
                                   "VALUES ($1, 1) RETURNING id", ev)
            await c.execute("INSERT INTO bso.investigation_evidence (investigation_id, evidence_id) VALUES ($1, $2)",
                            inv, ev)
            await c.execute("INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id) "
                            "VALUES ($1, $2)", inv, ver)
            exp = await c.fetchval("""INSERT INTO bso.processing_experiment
                                        (name, operation_name, operation_version, parameter_set, investigation_id,
                                         config_hash)
                                      VALUES ('s5', $1, $4, $2::jsonb, $3, 'h') RETURNING id""",
                                   op, json.dumps(params or {}), inv, version)
            await c.execute("""INSERT INTO bso.processing_experiment_input
                                 (experiment_id, evidence_version_id, input_role, input_order)
                               VALUES ($1, $2, 'INPUT', 0)""", exp, ver)
            job = await c.fetchval("""INSERT INTO bso.processing_job
                                        (experiment_id, idempotency_key, request_fingerprint, status, max_attempts)
                                      VALUES ($1, $2, 'fp', 'QUEUED', $3) RETURNING id""", exp, f"s5-{tag}",
                                   max_attempts)
        made.append(job)
        return Job(job, exp, inv, ver)

    yield make
    async with pool.acquire() as c:  # never leave a ready job for the next test to claim
        await c.execute("""UPDATE bso.processing_job SET status = 'FAILED', error_code = 'TEST_CLEANUP',
                                  lease_expires_at = NULL
                           WHERE id = ANY($1) AND status NOT IN ('SUCCEEDED', 'FAILED', 'CANCELLED')""", made)


def limits(tmp: Path, **kw: Any) -> Limits:
    base: dict[str, Any] = {"lease_seconds": 30, "heartbeat_seconds": 5, "wall_seconds": 30,
                            "retry_base_seconds": 0, "tmp_root": str(tmp)}
    base.update(kw)
    return Limits(**base)


async def job_row(pool: asyncpg.Pool, job: Job) -> asyncpg.Record:
    async with pool.acquire() as c:
        return await c.fetchrow("SELECT status::text AS status, attempt_count, error_code, result_manifest_id "
                                "FROM bso.processing_job WHERE id = $1", job.id)


async def attempts(pool: asyncpg.Pool, job: Job) -> list[tuple[int, str, str | None]]:
    async with pool.acquire() as c:
        rows = await c.fetch("SELECT attempt_number, state::text AS state, failure_code FROM bso.processing_attempt "
                             "WHERE processing_job_id = $1 ORDER BY attempt_number", job.id)
    return [(r["attempt_number"], r["state"], r["failure_code"]) for r in rows]


async def running(pool: asyncpg.Pool, job: Job, timeout: float = 10) -> None:
    """Wait until the job's attempt is RUNNING (no fixed sleeps: claims can be slow)."""
    deadline = asyncio.get_running_loop().time() + timeout
    while (1, "RUNNING", None) not in await attempts(pool, job):
        assert asyncio.get_running_loop().time() < deadline, "job was never claimed"
        await asyncio.sleep(0.05)


async def count(pool: asyncpg.Pool, sql: str, *args: Any) -> int:
    async with pool.acquire() as c:
        return int(await c.fetchval(sql, *args))


# --- success and publication ---------------------------------------------------------------------

async def test_success_publishes_everything_once_with_verified_artifacts(pool, seed, tmp_path) -> None:
    job = await seed("ok")
    store = LocalStorage(tmp_path / "s3")
    work = tmp_path / "work"
    work.mkdir()
    assert await run_once(pool, "w1", store, operations=OPS, limits=limits(work)) == "SUCCEEDED"

    row = await job_row(pool, job)
    assert row["status"] == "SUCCEEDED" and row["result_manifest_id"] is not None
    async with pool.acquire() as c:
        m = await c.fetchrow("""SELECT m.*, a.attempt_number FROM bso.processing_manifest m
                                JOIN bso.processing_attempt a ON a.id = m.processing_attempt_id
                                WHERE m.processing_job_id = $1""", job.id)
        content = json.loads(m["manifest_content"])
        prefix = f"jobs/{job.id}/{m['processing_attempt_id']}"
        assert m["manifest_uri"] == f"s3://bso-products/{prefix}/manifest.json"
        assert content["output"]["s3_uri"] == f"s3://bso-products/{prefix}/output.tif"
        stored = (tmp_path / "s3" / prefix / "output.tif").read_bytes()
        assert hashlib.sha256(stored).hexdigest() == content["output"]["sha256"]
        assert content["inputs"] == [str(job.input_version_id)]
        assert json.loads(m["scientific_validation"]) == {"status": "NOT_ASSESSED"}  # invariant 3
        derived = await c.fetchval("SELECT evidence_version_id FROM bso.derived_product "
                                   "WHERE processing_manifest_id = $1", m["id"])
        assert await c.fetchval("SELECT source_evidence_version_id FROM bso.derived_from_link "
                                "WHERE derived_evidence_version_id = $1", derived) == job.input_version_id
        assert await c.fetchval("SELECT investigation_id FROM bso.investigation_evidence_version "
                                "WHERE evidence_version_id = $1", derived) == job.investigation_id
    assert await attempts(pool, job) == [(1, "SUCCEEDED", None)]
    assert list(work.iterdir()) == []  # per-attempt temp directory removed


async def test_competing_workers_claim_a_job_once(pool, seed, tmp_path) -> None:
    job = await seed("ok", params={"sleep": 0.5})
    store = LocalStorage(tmp_path / "s3")
    outcomes = await asyncio.gather(*(run_once(pool, f"w{i}", store, operations=OPS, limits=limits(tmp_path))
                                      for i in range(6)))
    assert sorted(o for o in outcomes if o) == ["SUCCEEDED"]
    assert await attempts(pool, job) == [(1, "SUCCEEDED", None)]
    assert await count(pool, "SELECT count(*) FROM bso.processing_manifest WHERE processing_job_id = $1", job.id) == 1


# --- leases, fencing, recovery ---------------------------------------------------------------------

async def test_expired_lease_is_recovered_and_the_stale_worker_is_fenced_out(pool, seed, tmp_path) -> None:
    """Worker A claims and vanishes (its lease expires). B recovers and publishes. A's late
    heartbeat, failure report and publication all change nothing."""
    job = await seed("ok")
    async with pool.acquire() as c:
        a = await try_claim(c, "worker-A", lease_seconds=1)
    assert a is not None
    await asyncio.sleep(1.2)
    assert await run_once(pool, "worker-B", LocalStorage(tmp_path / "s3"), operations=OPS,
                          limits=limits(tmp_path)) == "SUCCEEDED"
    assert await attempts(pool, job) == [(1, "ABANDONED", None), (2, "SUCCEEDED", None)]

    async with pool.acquire() as c:
        expires = await c.fetchval("SELECT lease_expires_at FROM bso.processing_job WHERE id = $1", job.id)
        assert await renew_lease(c, job.id, a.lease_generation, a.attempt_id) is None
        assert await c.fetchval("SELECT lease_expires_at FROM bso.processing_job WHERE id = $1", job.id) == expires
        assert await mark_attempt_failed(c, job.id, a.attempt_id, a.lease_generation, "LATE", "late", True) is False
        manifest = build_manifest(operation_name="ok", operation_version="1", parameters={},
                                  input_version_ids=[job.input_version_id], output_s3_uri="s3://bso-products/x.tif",
                                  output_checksum="0" * 64, output_crs="EPSG:4326", output_shape=(1, 1),
                                  output_bytes=1, worker_id="worker-A", job_id=job.id, attempt_id=a.attempt_id)
        with pytest.raises(StaleLease):
            await publish_manifest(c, job_id=job.id, attempt_id=a.attempt_id, lease_generation=a.lease_generation,
                                   investigation_id=job.investigation_id, manifest=manifest,
                                   manifest_uri=f"s3://bso-products/jobs/{job.id}/{a.attempt_id}/manifest.json")
    assert (await job_row(pool, job))["status"] == "SUCCEEDED"
    assert await attempts(pool, job) == [(1, "ABANDONED", None), (2, "SUCCEEDED", None)]
    assert await count(pool, "SELECT count(*) FROM bso.processing_manifest WHERE processing_job_id = $1", job.id) == 1


async def test_lost_lease_mid_run_publishes_nothing(pool, seed, tmp_path) -> None:
    """The lease is taken over while the operation runs: the heartbeat notices, the child is
    killed, and nothing is uploaded or published by the evicted attempt."""
    job = await seed("ok", params={"sleep": 5})
    store = LocalStorage(tmp_path / "s3")
    run = asyncio.ensure_future(run_once(pool, "w1", store, operations=OPS,
                                         limits=limits(tmp_path, heartbeat_seconds=0.2)))
    await running(pool, job)
    async with pool.acquire() as c:  # another worker's claim bumped the generation
        await c.execute("UPDATE bso.processing_job SET lease_generation = lease_generation + 1 WHERE id = $1", job.id)
    assert await asyncio.wait_for(run, 10) == "LOST"
    assert store.keys == []
    assert await count(pool, "SELECT count(*) FROM bso.processing_manifest WHERE processing_job_id = $1", job.id) == 0


async def test_database_outage_longer_than_the_lease_stops_the_attempt(pool, seed, tmp_path, monkeypatch) -> None:
    """Stand-in for an unreachable database: renewals raise. Past the lease the worker must assume
    another worker may own the job, so it stops and publishes nothing."""
    job = await seed("ok", params={"sleep": 10})

    async def unreachable(*_a: Any, **_k: Any) -> None:
        raise ConnectionRefusedError("database unreachable")

    monkeypatch.setattr(jobs, "renew_lease", unreachable)
    store = LocalStorage(tmp_path / "s3")
    outcome = await asyncio.wait_for(run_once(pool, "w1", store, operations=OPS,
                                              limits=limits(tmp_path, lease_seconds=2, heartbeat_seconds=0.3)), 10)
    assert outcome == "LOST" and store.keys == []
    assert await attempts(pool, job) == [(1, "RUNNING", None)]  # left for lease-expiry recovery


async def test_terminated_database_connections_do_not_break_a_run(pool, seed, tmp_path) -> None:
    """Real fault: every pool backend is terminated mid-run. Renewals reconnect and the job finishes."""
    job = await seed("ok", params={"sleep": 1.5})
    run = asyncio.ensure_future(run_once(pool, "w1", LocalStorage(tmp_path / "s3"), operations=OPS,
                                         limits=limits(tmp_path, heartbeat_seconds=0.3)))
    await running(pool, job)
    await asyncio.sleep(0.4)  # let a heartbeat happen first
    killer = await asyncpg.connect(DSN)
    try:
        await killer.fetch("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                           "WHERE application_name = 'bso-s5-test' AND pid <> pg_backend_pid()")
    finally:
        await killer.close()
    assert await asyncio.wait_for(run, 15) == "SUCCEEDED"
    assert (await job_row(pool, job))["status"] == "SUCCEEDED"


# --- failures, retries, budgets ------------------------------------------------------------------

async def test_retryable_failures_are_bounded_by_max_attempts(pool, seed, tmp_path) -> None:
    job = await seed("flaky", max_attempts=2)
    store = LocalStorage(tmp_path / "s3")
    assert await run_once(pool, "w1", store, operations=OPS, limits=limits(tmp_path)) == "FAILED"
    assert (await job_row(pool, job))["status"] == "RETRY_WAIT"
    assert await run_once(pool, "w1", store, operations=OPS, limits=limits(tmp_path)) == "FAILED"
    row = await job_row(pool, job)
    assert (row["status"], row["error_code"], row["attempt_count"]) == ("FAILED", "ATTEMPTS_EXHAUSTED", 2)
    assert await attempts(pool, job) == [(1, "FAILED", "UPSTREAM_BUSY"), (2, "FAILED", "UPSTREAM_BUSY")]


async def test_a_worker_that_keeps_dying_does_not_retry_forever(pool, seed, tmp_path) -> None:
    job = await seed("ok", max_attempts=1)
    async with pool.acquire() as c:
        assert await try_claim(c, "dies", lease_seconds=1) is not None
    await asyncio.sleep(1.2)
    assert await run_once(pool, "w2", LocalStorage(tmp_path), operations=OPS, limits=limits(tmp_path)) is None
    row = await job_row(pool, job)
    assert (row["status"], row["error_code"]) == ("FAILED", "ATTEMPTS_EXHAUSTED")
    assert await attempts(pool, job) == [(1, "ABANDONED", None)]


async def test_backoff_grows_and_is_capped() -> None:
    lim = Limits(retry_base_seconds=30, retry_max_seconds=300)
    assert [jobs.backoff_seconds(n, lim) for n in (1, 2, 3, 4, 5)] == [30, 60, 120, 240, 300]


@pytest.mark.parametrize(("op", "kw", "code"), [
    ("broken", {}, "OPERATION_ERROR"),
    ("sleepy", {"wall_seconds": 1}, "TIME_LIMIT"),
    ("hog_memory", {"memory_bytes": 1024**3}, "RESOURCE_LIMIT"),
    ("write_huge", {"output_bytes": 8 * 1024**2}, "RESOURCE_LIMIT"),
    ("escape", {}, "OUTPUT_INVALID"),
])
async def test_operation_failures_and_resource_limits_are_final(pool, seed, tmp_path, op, kw, code) -> None:
    job = await seed(op)
    work = tmp_path / "work"
    work.mkdir()
    assert await run_once(pool, "w1", LocalStorage(tmp_path / "s3"), operations=OPS,
                          limits=limits(work, **kw)) == "FAILED"
    row = await job_row(pool, job)
    assert (row["status"], row["error_code"]) == ("FAILED", code)
    assert list(work.iterdir()) == []


async def test_unknown_operation_fails_without_running_anything(pool, seed, tmp_path) -> None:
    job = await seed("not_registered")
    assert await run_once(pool, "w1", LocalStorage(tmp_path), operations=OPS, limits=limits(tmp_path)) == "FAILED"
    assert (await job_row(pool, job))["error_code"] == "UNKNOWN_OPERATION"


async def test_the_operation_sees_no_credentials(pool, seed, tmp_path) -> None:
    job = await seed("environment")
    store = LocalStorage(tmp_path / "s3")
    assert await run_once(pool, "w1", store, operations=OPS, limits=limits(tmp_path)) == "SUCCEEDED"
    async with pool.acquire() as c:
        attempt = await c.fetchval("SELECT id FROM bso.processing_attempt WHERE processing_job_id = $1", job.id)
    names = (tmp_path / "s3" / f"jobs/{job.id}/{attempt}/output.tif").read_text().split("\n")
    assert not [n for n in names if any(s in n for s in ("DATABASE", "S3_", "SECRET", "JWT", "AWS", "PG"))]


# --- storage faults ---------------------------------------------------------------------------------

async def test_partial_upload_fails_the_attempt_and_the_retry_publishes_its_own_object(pool, seed, tmp_path) -> None:
    job = await seed("ok")
    root = tmp_path / "s3"
    assert await run_once(pool, "w1", LocalStorage(root, fail=lambda k: k.endswith("output.tif")),
                          operations=OPS, limits=limits(tmp_path)) == "FAILED"
    assert (await job_row(pool, job))["status"] == "RETRY_WAIT"
    assert await count(pool, "SELECT count(*) FROM bso.processing_manifest WHERE processing_job_id = $1", job.id) == 0
    assert await run_once(pool, "w1", LocalStorage(root), operations=OPS, limits=limits(tmp_path)) == "SUCCEEDED"
    async with pool.acquire() as c:
        first, second = [r["id"] for r in await c.fetch(
            "SELECT id FROM bso.processing_attempt WHERE processing_job_id = $1 ORDER BY attempt_number", job.id)]
        uri = json.loads(await c.fetchval("SELECT manifest_content FROM bso.processing_manifest "
                                          "WHERE processing_job_id = $1", job.id))["output"]["s3_uri"]
    assert uri == f"s3://bso-products/jobs/{job.id}/{second}/output.tif"  # never the partial object
    assert (root / f"jobs/{job.id}/{first}/output.tif").exists()  # the partial object is left, unreferenced


async def test_publication_failure_rolls_back_everything(pool, seed, tmp_path) -> None:
    """Deterministic database failure inside the publishing transaction: everything rolls back and
    the attempt records PUBLICATION_ERROR (not retried: it would fail the same way)."""
    job = await seed("ok")
    before = await count(pool, "SELECT count(*) FROM bso.evidence WHERE title = 'ok v1 output'")
    async with pool.acquire() as c:
        await c.execute("ALTER TABLE bso.derived_product ADD CONSTRAINT s5_publication_fault "
                        "CHECK (product_type <> 'ok') NOT VALID")
    try:
        assert await run_once(pool, "w1", LocalStorage(tmp_path / "s3"), operations=OPS,
                              limits=limits(tmp_path)) == "FAILED"
    finally:
        async with pool.acquire() as c:
            await c.execute("ALTER TABLE bso.derived_product DROP CONSTRAINT s5_publication_fault")
    assert await count(pool, "SELECT count(*) FROM bso.processing_manifest WHERE processing_job_id = $1", job.id) == 0
    assert await count(pool, "SELECT count(*) FROM bso.evidence WHERE title = 'ok v1 output'") == before
    assert await attempts(pool, job) == [(1, "FAILED", "PUBLICATION_ERROR")]  # the real cause is recorded
    assert (await job_row(pool, job))["status"] == "FAILED"


# --- cancellation ---------------------------------------------------------------------------------

async def test_cancel_requested_while_running_stops_the_child(pool, seed, tmp_path) -> None:
    job = await seed("sleepy")
    store = LocalStorage(tmp_path / "s3")
    run = asyncio.ensure_future(run_once(pool, "w1", store, operations=OPS,
                                         limits=limits(tmp_path, heartbeat_seconds=0.2)))
    await running(pool, job)
    async with pool.acquire() as c:
        await c.execute("UPDATE bso.processing_job SET status = 'CANCEL_REQUESTED' WHERE id = $1", job.id)
    assert await asyncio.wait_for(run, 10) == "CANCELLED"
    assert (await job_row(pool, job))["status"] == "CANCELLED"
    assert await attempts(pool, job) == [(1, "CANCELLED", None)]
    assert store.keys == []


async def test_cancel_of_an_unclaimed_job_is_finalised_at_claim(pool, seed, tmp_path) -> None:
    job = await seed("ok")
    async with pool.acquire() as c:
        await c.execute("UPDATE bso.processing_job SET status = 'CANCEL_REQUESTED' WHERE id = $1", job.id)
    assert await run_once(pool, "w1", LocalStorage(tmp_path), operations=OPS, limits=limits(tmp_path)) is None
    assert (await job_row(pool, job))["status"] == "CANCELLED"
    assert await attempts(pool, job) == []


# --- the production operation, without network -------------------------------------------------------

async def test_real_ndvi_operation_refuses_unfetchable_inputs(pool, seed, tmp_path) -> None:
    """Production registry: Copernicus-style s3:// band assets cannot be fetched (credentials)."""
    job = await seed("sentinel2_ndvi", version="1.0.0")  # seeded input has no catalogue snapshot
    outcome = await run_once(pool, "w1", LocalStorage(tmp_path), limits=limits(tmp_path))
    assert outcome == "FAILED"
    assert (await job_row(pool, job))["error_code"] == "METADATA_MISSING"  # no snapshot: no baseline, no guess



async def test_cancel_arriving_at_publication_is_recorded_as_cancelled(pool, seed, tmp_path) -> None:
    """Cancel lands after the last heartbeat (during upload): CANCELLED, not a lost lease."""
    job = await seed("ok")

    class CancelDuringUpload(LocalStorage):
        async def put(self, local: Path, key: str, sha256: str, size: int) -> str:
            if key.endswith("manifest.json"):
                async with pool.acquire() as c:
                    await c.execute("UPDATE bso.processing_job SET status = 'CANCEL_REQUESTED' WHERE id = $1", job.id)
            return await super().put(local, key, sha256, size)

    assert await run_once(pool, "w1", CancelDuringUpload(tmp_path / "s3"), operations=OPS,
                          limits=limits(tmp_path)) == "CANCELLED"
    assert (await job_row(pool, job))["status"] == "CANCELLED"
    assert await attempts(pool, job) == [(1, "CANCELLED", None)]
    assert await count(pool, "SELECT count(*) FROM bso.processing_manifest WHERE processing_job_id = $1", job.id) == 0


async def test_stopping_the_worker_kills_the_child(pool, seed, tmp_path) -> None:
    import os
    pidfile = tmp_path / "child.pid"
    job = await seed("sleepy", params={"pidfile": str(pidfile)})
    run = asyncio.ensure_future(run_once(pool, "w1", LocalStorage(tmp_path / "s3"), operations=OPS,
                                         limits=limits(tmp_path / "work")))
    (tmp_path / "work").mkdir()
    await running(pool, job)
    for _ in range(200):
        if pidfile.exists() and pidfile.read_text():
            break
        await asyncio.sleep(0.05)
    pid = int(pidfile.read_text())
    run.cancel()  # what SIGTERM does to the poll loop's current run
    await asyncio.gather(run, return_exceptions=True)
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
    assert list((tmp_path / "work").iterdir()) == []


async def test_a_hung_renewal_does_not_hang_the_worker(pool, seed, tmp_path, monkeypatch) -> None:
    job = await seed("ok", params={"sleep": 10})

    async def hang(*_a: Any, **_k: Any) -> None:
        await asyncio.sleep(3600)

    monkeypatch.setattr(jobs, "renew_lease", hang)
    outcome = await asyncio.wait_for(run_once(pool, "w1", LocalStorage(tmp_path / "s3"), operations=OPS,
                                              limits=limits(tmp_path, lease_seconds=2, heartbeat_seconds=0.3)), 10)
    assert outcome == "LOST"
    assert await attempts(pool, job) == [(1, "RUNNING", None)]


async def test_a_visual_only_operation_publishes_no_evidence(pool, seed, tmp_path) -> None:
    """source_preview is for looking, not measuring: manifest and object yes, evidence no (D-M04-8)."""
    job = await seed("source_preview")
    work = tmp_path / "work"
    work.mkdir()
    ops = {("source_preview", "1"): "s5_ops:ok"}
    assert await run_once(pool, "w1", LocalStorage(tmp_path / "s3"), operations=ops, limits=limits(work)) == "SUCCEEDED"
    row = await job_row(pool, job)
    assert await count(pool, "SELECT count(*) FROM bso.derived_product WHERE processing_manifest_id = $1",
                       row["result_manifest_id"]) == 0
    assert await count(pool, "SELECT count(*) FROM bso.investigation_evidence WHERE investigation_id = $1",
                       job.investigation_id) == 1  # only the input

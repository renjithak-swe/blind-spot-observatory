"""Fenced publication of a finished attempt (M02-S5).

One transaction, holding the job row lock, writes everything a success means: the manifest, the
attempt and job SUCCEEDED, the derived evidence version (linked to its investigation and to every
input version), and the derived_product row. If the attempt no longer holds the lease, StaleLease
is raised inside the transaction, so nothing at all is written.

The output object was uploaded beforehand to a path unique to the attempt, so a stale or failed
attempt can never overwrite another's object. The manifest row is the canonical pointer:
whichever attempt commits it is the published result.

Processing SUCCEEDED is not scientific suitability (invariant 3): scientific_validation is
recorded as NOT_ASSESSED; assessing it belongs to M05.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

import asyncpg

MANIFEST_SCHEMA_VERSION = "1.0"

# Operations whose output is not new evidence: previews are for looking, not measuring (D-M04-8);
# a replay re-checks an existing result (T34). Their manifest and object are published (tiles,
# provenance), but no evidence is created, so they can never be cited, compared or derived from.
# Outputs that are not evidence: a provider picture, a replay check, a missingness assessment.
NON_EVIDENCE_OPERATIONS = frozenset({"source_preview", "replay", "missingness"})


class StaleLease(Exception):
    """The attempt lost its lease before publishing."""


class CancelRequested(StaleLease):
    """The attempt still holds the lease, but the job was asked to stop: record CANCELLED."""


def build_manifest(*, operation_name: str, operation_version: str, parameters: dict[str, Any],
                   input_version_ids: list[uuid.UUID], output_s3_uri: str, output_checksum: str,
                   output_crs: str, output_shape: tuple[int, int], output_bytes: int, worker_id: str,
                   job_id: uuid.UUID, attempt_id: uuid.UUID, aoi_version_id: uuid.UUID | None = None,
                   input_details: list[dict[str, Any]] | None = None,
                   software: dict[str, str] | None = None, method: dict[str, Any] | None = None) -> dict[str, Any]:
    """Everything needed to identify the exact inputs and method (invariant 5)."""
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "operation": {"name": operation_name, "version": operation_version, "parameters": parameters},
        "inputs": [str(v) for v in input_version_ids],
        "input_details": input_details or [],  # each input's href and object version (ETag) as read
        "aoi_version_id": str(aoi_version_id) if aoi_version_id else None,
        "software": software or {},
        "method": method,  # profile, grid and statistics for methods that report them (M05)
        "output": {"s3_uri": output_s3_uri, "sha256": output_checksum, "bytes": output_bytes,
                   "crs": output_crs, "shape": list(output_shape)},
        "job_id": str(job_id),
        "attempt_id": str(attempt_id),
        "worker_id": worker_id,
        "produced_at": datetime.now(tz=UTC).isoformat(),
    }


def manifest_checksum(manifest: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


async def publish_manifest(
    conn: asyncpg.Connection,
    *,
    job_id: uuid.UUID,
    attempt_id: uuid.UUID,
    lease_generation: int,
    investigation_id: uuid.UUID,
    manifest: dict[str, Any],
    manifest_uri: str,
) -> uuid.UUID:
    """Publish under the fence and return the manifest id; raise StaleLease if not the holder."""
    now = datetime.now(tz=UTC)
    checksum = manifest_checksum(manifest)
    op = manifest["operation"]
    async with conn.transaction():
        job = await conn.fetchrow("""
            SELECT lease_generation, status::text AS status FROM bso.processing_job WHERE id = $1 FOR UPDATE
        """, job_id)
        if job is not None and job["lease_generation"] == lease_generation and job["status"] == "CANCEL_REQUESTED":
            raise CancelRequested(f"job {job_id}: cancel requested before publication")
        if job is None or job["lease_generation"] != lease_generation or job["status"] != "RUNNING":
            raise StaleLease(f"job {job_id}: generation {lease_generation} no longer holds the lease")
        attempt = await conn.execute("""
            UPDATE bso.processing_attempt SET state = 'SUCCEEDED', finished_at = $1
            WHERE id = $2 AND processing_job_id = $3 AND lease_generation = $4 AND state = 'RUNNING'
        """, now, attempt_id, job_id, lease_generation)
        if attempt != "UPDATE 1":
            raise StaleLease(f"attempt {attempt_id} is no longer running")

        manifest_id = await conn.fetchval("""
            INSERT INTO bso.processing_manifest
                (processing_job_id, processing_attempt_id, manifest_uri, manifest_content, manifest_checksum,
                 schema_version, technical_validation, scientific_validation, published_at)
            VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7::jsonb, $8::jsonb, $9)
            RETURNING id
        """, job_id, attempt_id, manifest_uri, json.dumps(manifest), checksum, MANIFEST_SCHEMA_VERSION,
            # The worker computed the sha256; storage confirmed the size and the hash metadata it was
            # given. The store did not recompute the hash (S5 review M6).
            json.dumps({"output_bytes_verified": True, "output_sha256_source": "worker",
                        "output_bytes": manifest["output"]["bytes"]}),
            json.dumps({"status": "NOT_ASSESSED"}), now)

        if op["name"] not in NON_EVIDENCE_OPERATIONS:
            await _derived_evidence(conn, investigation_id, manifest_id, manifest)

        await conn.execute("""
            UPDATE bso.processing_job
            SET status = 'SUCCEEDED', result_manifest_id = $1, finished_at = $2, updated_at = $2,
                lease_owner = NULL, lease_expires_at = NULL, error_code = NULL, error_detail = NULL
            WHERE id = $3
        """, manifest_id, now, job_id)
    return uuid.UUID(str(manifest_id))


async def _derived_evidence(conn: asyncpg.Connection, investigation_id: uuid.UUID, manifest_id: Any,
                            manifest: dict[str, Any]) -> None:
    op = manifest["operation"]
    # The derived product is new evidence: one version, scoped to this investigation, linked to
    # every input version it was computed from (invariant 5).
    ev_id = await conn.fetchval("""
        INSERT INTO bso.evidence (title, evidence_kind, epistemic_class)
        VALUES ($1, 'DERIVED_PRODUCT', 'EMPIRICAL') RETURNING id
    """, f"{op['name']} v{op['version']} output")  # epistemic class of derived products: M05 (D-S5-1)
    ev_ver_id = await conn.fetchval(
        "INSERT INTO bso.evidence_version (evidence_id, version_number) VALUES ($1, 1) RETURNING id", ev_id)
    await conn.execute("""INSERT INTO bso.investigation_evidence (investigation_id, evidence_id)
                          VALUES ($1, $2) ON CONFLICT DO NOTHING""", investigation_id, ev_id)
    await conn.execute("""INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id)
                          VALUES ($1, $2)""", investigation_id, ev_ver_id)
    for source in manifest["inputs"]:
        await conn.execute("""
            INSERT INTO bso.derived_from_link
                (derived_evidence_version_id, source_evidence_version_id, derivation_method)
            VALUES ($1, $2, $3) ON CONFLICT DO NOTHING
        """, ev_ver_id, uuid.UUID(source), f"{op['name']}@{op['version']}")
    await conn.execute("""
        INSERT INTO bso.derived_product (evidence_version_id, processing_manifest_id, product_type)
        VALUES ($1, $2, $3)
    """, ev_ver_id, manifest_id, op["name"])

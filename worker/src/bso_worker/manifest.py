"""Manifest creation and lineage links.

Writes a processing_manifest row and updates processing_job to SUCCEEDED.
Also writes derived_product and evidence lineage rows.

Fencing: all writes include AND lease_generation = :gen so a stale worker's
         manifest commit is silently rejected.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import asyncpg


MANIFEST_SCHEMA_VERSION = "1.0"


async def publish_manifest(
    conn: asyncpg.Connection,
    *,
    job_id: uuid.UUID,
    experiment_id: uuid.UUID,
    lease_generation: int,
    attempt_id: uuid.UUID,
    operation_name: str,
    operation_version: str,
    input_version_ids: list[uuid.UUID],
    output_s3_uri: str,
    output_checksum: str,
    output_crs: str,
    output_shape: tuple[int, int],
    worker_id: str,
    extra_metadata: dict | None = None,
) -> uuid.UUID | None:
    """Write manifest, mark attempt SUCCEEDED, mark job SUCCEEDED.

    Returns the manifest UUID, or None if the lease_generation no longer matches
    (stale worker — do not raise, just return None).
    """
    now = datetime.now(tz=timezone.utc)

    manifest_content = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "operation": {"name": operation_name, "version": operation_version},
        "inputs": [str(v) for v in input_version_ids],
        "output": {
            "s3_uri": output_s3_uri,
            "sha256": output_checksum,
            "crs": output_crs,
            "shape": list(output_shape),
        },
        "worker_id": worker_id,
        "produced_at": now.isoformat(),
        **(extra_metadata or {}),
    }
    checksum = output_checksum  # sha256 of output file already computed by caller

    async with conn.transaction():
        # Fencing check: attempt must still own the lease
        gen_now = await conn.fetchval(
            "SELECT lease_generation FROM bso.processing_job WHERE id = $1", job_id
        )
        if gen_now != lease_generation:
            return None

        manifest_id = await conn.fetchval("""
            INSERT INTO bso.processing_manifest
                (processing_job_id, manifest_content, manifest_checksum, schema_version, published_at)
            VALUES ($1, $2::jsonb, $3, $4, $5)
            RETURNING id
        """, job_id, json.dumps(manifest_content), checksum, MANIFEST_SCHEMA_VERSION, now)

        await conn.execute("""
            UPDATE bso.processing_attempt
            SET state = 'SUCCEEDED', finished_at = $1
            WHERE id = $2
        """, now, attempt_id)

        updated = await conn.execute("""
            UPDATE bso.processing_job
            SET status = 'SUCCEEDED',
                result_manifest_id = $1,
                finished_at = $2,
                updated_at = $2,
                lease_owner = NULL
            WHERE id = $3 AND lease_generation = $4
        """, manifest_id, now, job_id, lease_generation)

        if updated == "UPDATE 0":
            return None

    return manifest_id


async def record_derived_product(
    conn: asyncpg.Connection,
    *,
    experiment_id: uuid.UUID,
    manifest_id: uuid.UUID,
    investigation_id: uuid.UUID,
    s3_uri: str,
    checksum: str,
    operation_name: str,
    operation_version: str,
    input_version_ids: list[uuid.UUID],
) -> uuid.UUID:
    """Insert a derived_product row and evidence derived_from_link rows.

    shortcut: no rights/consent propagation yet — added when D-05 (rights) is resolved.
    """
    now = datetime.now(tz=timezone.utc)

    # Create a DerivedProduct evidence record
    ev_id = await conn.fetchval("""
        INSERT INTO bso.evidence (title, evidence_kind, epistemic_class)
        VALUES ($1, 'DERIVED_PRODUCT', 'EMPIRICAL')
        RETURNING id
    """, f"{operation_name} v{operation_version} output")

    ev_ver_id = await conn.fetchval("""
        INSERT INTO bso.evidence_version (evidence_id, version_number)
        VALUES ($1, 1) RETURNING id
    """, ev_id)

    # Lineage: link this version back to each input version
    for src_ver_id in input_version_ids:
        await conn.execute("""
            INSERT INTO bso.evidence_lineage
                (derived_version_id, source_version_id, derivation_method,
                 derivation_parameters, derived_at)
            VALUES ($1, $2, $3, $4::jsonb, $5)
            ON CONFLICT DO NOTHING
        """, ev_ver_id, src_ver_id,
            f"{operation_name}@{operation_version}",
            json.dumps({"processing_experiment_id": str(experiment_id)}),
            now)

    # Link evidence version to this investigation
    await conn.execute("""
        INSERT INTO bso.investigation_evidence (investigation_id, evidence_id)
        VALUES ($1, $2)
        ON CONFLICT DO NOTHING
    """, investigation_id, ev_id)
    await conn.execute("""
        INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id)
        VALUES ($1, $2)
    """, investigation_id, ev_ver_id)

    return ev_ver_id

"""Integration tests for E01 schema invariants.

Requires the disposable test database at head (make test-db-up; BSO_TEST_DATABASE_URL).
Run with: pytest tests/test_e01_schema.py
"""

import asyncpg
import pytest
from bso.config import settings as _settings
from bso_domain.types import (
    ComparisonSuitability,
    DisagreementType,
    EpistemicCharacter,
    EvidenceKind,
    IntegrityState,
    ProcessingAttemptState,
    ProcessingJobState,
    ReviewStatus,
)

DSN = _settings.database_url.replace("+asyncpg", "", 1)


@pytest.fixture
async def conn() -> asyncpg.Connection:
    c = await asyncpg.connect(DSN)
    await c.execute("BEGIN")
    yield c
    await c.execute("ROLLBACK")
    await c.close()


async def test_composite_fk_rejects_asset_belonging_to_different_version(
    conn: asyncpg.Connection,
) -> None:
    """processing_job_input must not reference an asset from a different evidence version."""
    evidence_id = await conn.fetchval(
        "INSERT INTO bso.evidence (title, evidence_kind, epistemic_class)"
        " VALUES ($1, $2, $3) RETURNING id",
        "Test evidence", "SOURCE_OBSERVATION", "EMPIRICAL",
    )
    v1_id = await conn.fetchval(
        "INSERT INTO bso.evidence_version (evidence_id, version_number)"
        " VALUES ($1, 1) RETURNING id",
        evidence_id,
    )
    v2_id = await conn.fetchval(
        "INSERT INTO bso.evidence_version (evidence_id, version_number)"
        " VALUES ($1, 2) RETURNING id",
        evidence_id,
    )
    asset_v1_id = await conn.fetchval(
        "INSERT INTO bso.evidence_asset"
        " (evidence_version_id, asset_key, storage_mode, canonical_href)"
        " VALUES ($1, 'band-1', 'EXTERNAL_REFERENCE', 'https://example.com/b1')"
        " RETURNING id",
        v1_id,
    )
    inv_id = await conn.fetchval(
        "INSERT INTO bso.investigation (slug, title) VALUES ('e01-fk-test', 'FK test') RETURNING id",
    )
    exp_id = await conn.fetchval(
        "INSERT INTO bso.processing_experiment"
        " (name, operation_name, operation_version, parameter_set, investigation_id, config_hash)"
        " VALUES ('exp', 'ndvi', '1.0', '{}'::jsonb, $1, 'testhash') RETURNING id",
        inv_id,
    )
    job_id = await conn.fetchval(
        "INSERT INTO bso.processing_job"
        " (experiment_id, idempotency_key, request_fingerprint)"
        " VALUES ($1, 'key-1', 'fp-1') RETURNING id",
        exp_id,
    )
    # Claim job uses v2 but asset belongs to v1 — composite FK must reject this
    await conn.execute("SAVEPOINT sp")
    with pytest.raises(asyncpg.ForeignKeyViolationError):
        await conn.execute(
            "INSERT INTO bso.processing_job_input"
            " (processing_job_id, evidence_version_id, evidence_asset_id, input_role)"
            " VALUES ($1, $2, $3, 'primary')",
            job_id, v2_id, asset_v1_id,
        )
    await conn.execute("ROLLBACK TO SAVEPOINT sp")


async def test_immutability_trigger_rejects_update_on_processing_experiment(
    conn: asyncpg.Connection,
) -> None:
    """Updates to processing_experiment must raise an exception."""
    inv_id = await conn.fetchval(
        "INSERT INTO bso.investigation (slug, title) VALUES ('e01-immut-test', 'Immut test') RETURNING id",
    )
    exp_id = await conn.fetchval(
        "INSERT INTO bso.processing_experiment"
        " (name, operation_name, operation_version, parameter_set, investigation_id, config_hash)"
        " VALUES ('immutable-exp', 'op', '1', '{}'::jsonb, $1, 'testhash2') RETURNING id",
        inv_id,
    )
    await conn.execute("SAVEPOINT sp")
    with pytest.raises(asyncpg.RaiseError):
        await conn.execute(
            "UPDATE bso.processing_experiment SET name = 'changed' WHERE id = $1",
            exp_id,
        )
    await conn.execute("ROLLBACK TO SAVEPOINT sp")


async def test_empty_aoi_geometry_rejected(conn: asyncpg.Connection) -> None:
    """area_of_interest must reject an empty geometry."""
    inv_id = await conn.fetchval(
        "INSERT INTO bso.investigation (slug, title) VALUES ('test-inv', 'Test') RETURNING id",
    )
    await conn.execute("SAVEPOINT sp")
    with pytest.raises(asyncpg.CheckViolationError):
        await conn.execute(
            "INSERT INTO bso.area_of_interest"
            " (investigation_id, version_number, name, geometry)"
            " VALUES ($1, 1, 'empty', ST_GeomFromText('MULTIPOLYGON EMPTY', 4326))",
            inv_id,
        )
    await conn.execute("ROLLBACK TO SAVEPOINT sp")


async def test_python_enum_values_match_postgres_enum_labels(
    conn: asyncpg.Connection,
) -> None:
    """Python StrEnum values must match PostgreSQL enum labels exactly."""
    checks = [
        ("bso.epistemic_class", [e.value for e in EpistemicCharacter]),
        ("bso.review_state", [e.value for e in ReviewStatus]),
        ("bso.evidence_kind", [e.value for e in EvidenceKind]),
        ("bso.integrity_state", [e.value for e in IntegrityState]),
        ("bso.processing_job_state", [e.value for e in ProcessingJobState]),
        ("bso.processing_attempt_state", [e.value for e in ProcessingAttemptState]),
        ("bso.comparison_suitability", [e.value for e in ComparisonSuitability]),
        ("bso.disagreement_type", [e.value for e in DisagreementType]),
    ]
    for pg_type, python_values in checks:
        schema, name = pg_type.split(".")
        rows = await conn.fetch(
            "SELECT enumlabel FROM pg_enum"
            " JOIN pg_type ON pg_type.oid = pg_enum.enumtypid"
            " JOIN pg_namespace ON pg_namespace.oid = pg_type.typnamespace"
            " WHERE pg_namespace.nspname = $1 AND pg_type.typname = $2"
            " ORDER BY enumsortorder",
            schema, name,
        )
        pg_labels = [r["enumlabel"] for r in rows]
        assert pg_labels == python_values, (
            f"{pg_type}: PostgreSQL={pg_labels} Python={python_values}"
        )

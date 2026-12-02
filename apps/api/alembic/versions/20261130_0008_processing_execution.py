"""processing_execution: processing_attempt, processing_manifest, derived_product

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-30
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.processing_attempt (
            id                UUID                          PRIMARY KEY DEFAULT gen_random_uuid(),
            processing_job_id UUID                          NOT NULL REFERENCES bso.processing_job(id),
            attempt_number    INTEGER                       NOT NULL CHECK (attempt_number > 0),
            state             bso.processing_attempt_state  NOT NULL DEFAULT 'RUNNING',
            worker_id         TEXT                          NOT NULL,
            lease_generation  BIGINT                        NOT NULL CHECK (lease_generation > 0),
            lease_expires_at  TIMESTAMPTZ,
            heartbeat_at      TIMESTAMPTZ,
            started_at        TIMESTAMPTZ                   NOT NULL DEFAULT now(),
            finished_at       TIMESTAMPTZ,
            failure_code      TEXT,
            failure_message   TEXT,
            resource_usage    JSONB                         NOT NULL DEFAULT '{}',
            UNIQUE (processing_job_id, attempt_number),
            UNIQUE (processing_job_id, lease_generation),
            UNIQUE (processing_job_id, id),
            CHECK (finished_at IS NULL OR finished_at >= started_at)
        )
    """)
    op.execute("""
        CREATE INDEX idx_attempt_job
            ON bso.processing_attempt (processing_job_id, attempt_number DESC)
    """)
    op.execute("""
        CREATE INDEX idx_attempt_lease
            ON bso.processing_attempt (state, lease_expires_at)
    """)
    op.execute("""
        CREATE TABLE bso.processing_manifest (
            id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            processing_job_id    UUID        NOT NULL REFERENCES bso.processing_job(id),
            processing_attempt_id UUID       NOT NULL REFERENCES bso.processing_attempt(id),
            manifest_uri         TEXT        NOT NULL,
            manifest_checksum    TEXT        NOT NULL,
            schema_version       TEXT        NOT NULL,
            technical_validation  JSONB      NOT NULL,
            scientific_validation JSONB      NOT NULL,
            published_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (processing_job_id),
            UNIQUE (manifest_uri)
        )
    """)
    # Composite FK ensures the attempt belongs to the same job as the manifest.
    # Relies on UNIQUE(processing_job_id, id) on processing_attempt above.
    op.execute("""
        ALTER TABLE bso.processing_manifest
            ADD CONSTRAINT fk_manifest_attempt_same_job
            FOREIGN KEY (processing_job_id, processing_attempt_id)
            REFERENCES bso.processing_attempt (processing_job_id, id)
    """)
    op.execute("""
        CREATE TABLE bso.derived_product (
            id                    UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            evidence_version_id   UUID        NOT NULL REFERENCES bso.evidence_version(id),
            processing_manifest_id UUID       NOT NULL REFERENCES bso.processing_manifest(id),
            product_type          TEXT        NOT NULL,
            created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (evidence_version_id),
            UNIQUE (processing_manifest_id)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bso.derived_product")
    op.execute("""
        ALTER TABLE bso.processing_manifest
            DROP CONSTRAINT IF EXISTS fk_manifest_attempt_same_job
    """)
    op.execute("DROP TABLE IF EXISTS bso.processing_manifest")
    op.execute("DROP INDEX IF EXISTS bso.idx_attempt_lease")
    op.execute("DROP INDEX IF EXISTS bso.idx_attempt_job")
    op.execute("DROP TABLE IF EXISTS bso.processing_attempt")

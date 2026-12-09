"""processing_core: processing_experiment, processing_job, processing_job_input

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-30
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.processing_experiment (
            id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            name                 TEXT        NOT NULL,
            description          TEXT,
            operation_name       TEXT        NOT NULL,
            operation_version    TEXT        NOT NULL,
            parameter_set        JSONB       NOT NULL,
            algorithm_digest     TEXT,
            environment_digest   TEXT,
            parent_experiment_id UUID        REFERENCES bso.processing_experiment(id),
            created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX idx_processing_experiment_parent
            ON bso.processing_experiment (parent_experiment_id)
            WHERE parent_experiment_id IS NOT NULL
    """)
    op.execute("""
        CREATE TABLE bso.processing_job (
            id                UUID                     PRIMARY KEY DEFAULT gen_random_uuid(),
            experiment_id     UUID                     NOT NULL REFERENCES bso.processing_experiment(id),
            investigation_id  UUID                     REFERENCES bso.investigation(id),
            aoi_version_id    UUID                     REFERENCES bso.area_of_interest(id),
            idempotency_key   TEXT                     NOT NULL,
            request_fingerprint TEXT                   NOT NULL,
            status            bso.processing_job_state NOT NULL DEFAULT 'QUEUED',
            retry_of_job_id   UUID                     REFERENCES bso.processing_job(id),
            attempt_count     INTEGER                  NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
            max_attempts      INTEGER                  NOT NULL DEFAULT 3 CHECK (max_attempts > 0),
            available_at      TIMESTAMPTZ              NOT NULL DEFAULT now(),
            created_at        TIMESTAMPTZ              NOT NULL DEFAULT now(),
            updated_at        TIMESTAMPTZ              NOT NULL DEFAULT now(),
            UNIQUE (idempotency_key)
        )
    """)
    op.execute("""
        CREATE INDEX idx_processing_job_queue
            ON bso.processing_job (status, available_at, created_at)
    """)
    op.execute("""
        CREATE INDEX idx_processing_job_investigation
            ON bso.processing_job (investigation_id)
            WHERE investigation_id IS NOT NULL
    """)
    op.execute("""
        CREATE TABLE bso.processing_job_input (
            processing_job_id   UUID    NOT NULL REFERENCES bso.processing_job(id),
            evidence_version_id UUID    NOT NULL REFERENCES bso.evidence_version(id),
            evidence_asset_id   UUID    NOT NULL REFERENCES bso.evidence_asset(id),
            input_role          TEXT    NOT NULL,
            input_order         INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (processing_job_id, evidence_asset_id, input_role)
        )
    """)
    # Composite FK ensures the asset belongs to the declared evidence version.
    # Relies on UNIQUE(id, evidence_version_id) added to evidence_asset in migration 0005.
    op.execute("""
        ALTER TABLE bso.processing_job_input
            ADD CONSTRAINT fk_job_input_asset_version
            FOREIGN KEY (evidence_asset_id, evidence_version_id)
            REFERENCES bso.evidence_asset (id, evidence_version_id)
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE bso.processing_job_input
            DROP CONSTRAINT IF EXISTS fk_job_input_asset_version
    """)
    op.execute("DROP TABLE IF EXISTS bso.processing_job_input")
    op.execute("DROP INDEX IF EXISTS bso.idx_processing_job_investigation")
    op.execute("DROP INDEX IF EXISTS bso.idx_processing_job_queue")
    op.execute("DROP TABLE IF EXISTS bso.processing_job")
    op.execute("DROP INDEX IF EXISTS bso.idx_processing_experiment_parent")
    op.execute("DROP TABLE IF EXISTS bso.processing_experiment")

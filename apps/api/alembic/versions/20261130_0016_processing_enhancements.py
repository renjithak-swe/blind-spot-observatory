"""processing_enhancements: lease fields on processing_job, investigation/aoi/config_hash
on processing_experiment, processing_experiment_input table, manifest_content on
processing_manifest.

Revision ID: 0016
Revises: 0015
Create Date: 2026-11-30
"""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- processing_experiment: add scientific context columns ---
    # Tables are empty; NOT NULL without DEFAULT is correct (unknown ≠ empty string).
    op.execute("""
        ALTER TABLE bso.processing_experiment
            ADD COLUMN investigation_id UUID NOT NULL
                REFERENCES bso.investigation(id),
            ADD COLUMN aoi_version_id UUID
                REFERENCES bso.area_of_interest(id),
            ADD COLUMN config_hash TEXT NOT NULL
    """)
    op.execute("""
        CREATE INDEX idx_processing_experiment_investigation
            ON bso.processing_experiment (investigation_id)
    """)

    # --- processing_experiment_input: FK-enforced input declaration ---
    # Replaces the JSONB list approach; ensures evidence versions actually exist.
    op.execute("""
        CREATE TABLE bso.processing_experiment_input (
            experiment_id       UUID NOT NULL
                REFERENCES bso.processing_experiment(id),
            evidence_version_id UUID NOT NULL
                REFERENCES bso.evidence_version(id),
            input_role          TEXT NOT NULL,
            input_order         INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (experiment_id, evidence_version_id, input_role)
        )
    """)

    # --- processing_job: lease/fencing/completion fields ---
    op.execute("""
        ALTER TABLE bso.processing_job
            ADD COLUMN lease_owner TEXT,
            ADD COLUMN lease_expires_at TIMESTAMPTZ,
            ADD COLUMN lease_generation BIGINT NOT NULL DEFAULT 0,
            ADD COLUMN cancel_requested_at TIMESTAMPTZ,
            ADD COLUMN started_at TIMESTAMPTZ,
            ADD COLUMN finished_at TIMESTAMPTZ,
            ADD COLUMN error_code TEXT,
            ADD COLUMN error_detail TEXT,
            ADD COLUMN result_manifest_id UUID
                REFERENCES bso.processing_manifest(id)
    """)
    # Index for the claim query: pick QUEUED or expired-RUNNING jobs.
    op.execute("""
        CREATE INDEX idx_processing_job_claimable
            ON bso.processing_job (status, available_at)
            WHERE status IN ('QUEUED', 'RETRY_WAIT')
    """)
    op.execute("""
        CREATE INDEX idx_processing_job_expired_lease
            ON bso.processing_job (status, lease_expires_at)
            WHERE status = 'RUNNING'
    """)

    # --- processing_manifest: add manifest_content for server-side retrieval ---
    # Immutability trigger blocks UPDATE; content must be supplied at INSERT time.
    op.execute("""
        ALTER TABLE bso.processing_manifest
            ADD COLUMN manifest_content JSONB NOT NULL DEFAULT '{}'
    """)
    # Remove the NOT NULL DEFAULT immediately — it only existed to satisfy ADD COLUMN
    # on a potentially non-empty table (defensive; table is actually empty here).
    op.execute("""
        ALTER TABLE bso.processing_manifest
            ALTER COLUMN manifest_content DROP DEFAULT
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.idx_processing_job_expired_lease")
    op.execute("DROP INDEX IF EXISTS bso.idx_processing_job_claimable")
    op.execute("""
        ALTER TABLE bso.processing_job
            DROP COLUMN IF EXISTS result_manifest_id,
            DROP COLUMN IF EXISTS error_detail,
            DROP COLUMN IF EXISTS error_code,
            DROP COLUMN IF EXISTS finished_at,
            DROP COLUMN IF EXISTS started_at,
            DROP COLUMN IF EXISTS cancel_requested_at,
            DROP COLUMN IF EXISTS lease_generation,
            DROP COLUMN IF EXISTS lease_expires_at,
            DROP COLUMN IF EXISTS lease_owner
    """)
    op.execute("DROP TABLE IF EXISTS bso.processing_experiment_input")
    op.execute("DROP INDEX IF EXISTS bso.idx_processing_experiment_investigation")
    op.execute("""
        ALTER TABLE bso.processing_experiment
            DROP COLUMN IF EXISTS config_hash,
            DROP COLUMN IF EXISTS aoi_version_id,
            DROP COLUMN IF EXISTS investigation_id
    """)
    op.execute("""
        ALTER TABLE bso.processing_manifest
            DROP COLUMN IF EXISTS manifest_content
    """)

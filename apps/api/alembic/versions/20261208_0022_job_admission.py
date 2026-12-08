"""M02-S3: processing job admission.

- The idempotency key is unique per experiment, not globally: a global key let one user learn,
  through a 409, that another user's experiment had used a key.
- processing_job.requested_by_actor_id records who queued the job, for per-actor quotas.
  Legacy jobs keep NULL (never auto-assigned).

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-08
"""

import os

from alembic import op
from sqlalchemy import text

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE bso.processing_job ADD COLUMN requested_by_actor_id UUID REFERENCES bso.actor(id)")
    op.execute("ALTER TABLE bso.processing_job DROP CONSTRAINT processing_job_idempotency_key_key")
    op.execute("""ALTER TABLE bso.processing_job
                  ADD CONSTRAINT uq_processing_job_experiment_key UNIQUE (experiment_id, idempotency_key)""")
    op.execute("""CREATE INDEX idx_processing_job_active_requester ON bso.processing_job (requested_by_actor_id)
                  WHERE status IN ('QUEUED', 'RUNNING', 'RETRY_WAIT', 'CANCEL_REQUESTED')""")


def downgrade() -> None:
    dup = op.get_bind().execute(text(
        "SELECT count(*) FROM (SELECT idempotency_key FROM bso.processing_job GROUP BY 1 HAVING count(*) > 1) d"
    )).scalar_one()
    if dup and os.environ.get("BSO_ALLOW_DESTRUCTIVE_DOWNGRADE") != "1":
        raise RuntimeError(f"refusing to downgrade 0022: {dup} idempotency keys are reused across experiments")
    if dup:
        # Test databases only. Jobs carry attempts and manifests, so none is deleted: every reuse
        # after the first (by created_at, then id) gets its job id appended to stay unique.
        op.execute("""UPDATE bso.processing_job j SET idempotency_key = j.idempotency_key || ':' || j.id
                      WHERE EXISTS (SELECT 1 FROM bso.processing_job k
                                    WHERE k.idempotency_key = j.idempotency_key
                                      AND (k.created_at, k.id) < (j.created_at, j.id))""")
    op.execute("DROP INDEX IF EXISTS bso.idx_processing_job_active_requester")
    op.execute("ALTER TABLE bso.processing_job DROP CONSTRAINT uq_processing_job_experiment_key")
    op.execute("ALTER TABLE bso.processing_job ADD CONSTRAINT processing_job_idempotency_key_key UNIQUE (idempotency_key)")
    op.execute("ALTER TABLE bso.processing_job DROP COLUMN requested_by_actor_id")

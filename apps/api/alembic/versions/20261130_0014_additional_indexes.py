"""additional_indexes: extra query-pattern indexes not covered inline

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-30
"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Evidence discovery: kind and epistemic class filters
    op.execute("""
        CREATE INDEX idx_evidence_kind_epistemic
            ON bso.evidence (evidence_kind, epistemic_class)
    """)
    # Join from processing_job to its experiment
    op.execute("""
        CREATE INDEX idx_processing_job_experiment
            ON bso.processing_job (experiment_id)
    """)
    # Claim lookup by epistemic class and review state
    op.execute("""
        CREATE INDEX idx_claim_epistemic_review
            ON bso.claim (epistemic_class, review_state)
    """)
    # Contribution lookup by review state (moderation workflow)
    op.execute("""
        CREATE INDEX idx_contribution_review_state
            ON bso.contribution (review_state, status)
    """)
    # Withdrawal: open requests (no completed_at)
    op.execute("""
        CREATE INDEX idx_withdrawal_open
            ON bso.withdrawal_request (containment_status)
            WHERE completed_at IS NULL
    """)
    # Processing attempts: active lease monitoring
    op.execute("""
        CREATE INDEX idx_attempt_active_leases
            ON bso.processing_attempt (lease_expires_at)
            WHERE state = 'RUNNING'
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.idx_attempt_active_leases")
    op.execute("DROP INDEX IF EXISTS bso.idx_withdrawal_open")
    op.execute("DROP INDEX IF EXISTS bso.idx_contribution_review_state")
    op.execute("DROP INDEX IF EXISTS bso.idx_claim_epistemic_review")
    op.execute("DROP INDEX IF EXISTS bso.idx_processing_job_experiment")
    op.execute("DROP INDEX IF EXISTS bso.idx_evidence_kind_epistemic")

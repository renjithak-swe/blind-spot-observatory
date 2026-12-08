"""Recovery gate: remember when the restored backup was taken (review finding: an export older
than the backup must be refused, or reconciliation could apply stale disclosure state).

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-08
"""

from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE bso.recovery_state ADD COLUMN backup_taken_at TIMESTAMPTZ")


def downgrade() -> None:
    op.execute("ALTER TABLE bso.recovery_state DROP COLUMN backup_taken_at")

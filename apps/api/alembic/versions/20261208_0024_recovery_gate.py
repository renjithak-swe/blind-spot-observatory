"""M02 recovery gate (owner item 2).

bso.recovery_state holds one row. The API and worker serve only while that row exists and says
`serving`. Backups exclude this table's data (scripts/backup.py), so a restored database starts
with no row: closed. The restore procedure also closes it explicitly after running migrations,
because migrating a backup taken before this revision would otherwise insert an open row.
Only reconciliation of disclosure and withdrawal state (bso/recovery.py) opens it again.

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-08
"""

from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.recovery_state (
            id SMALLINT PRIMARY KEY CHECK (id = 1),
            serving BOOLEAN NOT NULL,
            restored_from TEXT,
            restored_at TIMESTAMPTZ,
            reconciled_at TIMESTAMPTZ,
            reconciliation_source_sha256 TEXT,
            reconciliation_summary JSONB
        )
    """)
    # A database migrated in place was never restored: it serves.
    op.execute("INSERT INTO bso.recovery_state (id, serving) VALUES (1, true)")


def downgrade() -> None:
    op.execute("DROP TABLE bso.recovery_state")

"""limitation_investigation_fk: add nullable investigation_id to limitation so
blind-spot records can be associated directly with an investigation without
requiring an evidence version link.

Revision ID: 0017
Revises: 0016
Create Date: 2026-11-30
"""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE bso.limitation
            ADD COLUMN investigation_id UUID
                REFERENCES bso.investigation(id) ON DELETE SET NULL
    """)
    op.execute("""
        CREATE INDEX ix_limitation_investigation_id
            ON bso.limitation (investigation_id)
            WHERE investigation_id IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.ix_limitation_investigation_id")
    op.execute("ALTER TABLE bso.limitation DROP COLUMN IF EXISTS investigation_id")

"""Acquisition identity key (M04-S2, T03).

Platform + grid tile + datatake (processing baseline removed), computed by
bso.modules.catalogue.domain.acquisition_key. NULL when any part is unreported: unknown identity
is never treated as "same acquisition". Rows are never merged; the key only groups them.

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-09
"""

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE bso.acquisition ADD COLUMN identity_key TEXT")
    op.execute("CREATE INDEX ix_acquisition_identity_key ON bso.acquisition (identity_key)")


def downgrade() -> None:
    op.execute("DROP INDEX bso.ix_acquisition_identity_key")
    op.execute("ALTER TABLE bso.acquisition DROP COLUMN identity_key")

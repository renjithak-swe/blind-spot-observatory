"""Licence snapshot on each evidence version (M04-S4, Sensor Passport).

Taken from the live collection (`license` + its `rel=license` link) when the version is created,
and never updated: the passport shows the terms as recorded at registration. NULL for versions
created before this migration (shown as UNKNOWN, never guessed).

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-09
"""

from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE bso.evidence_version ADD COLUMN source_licence JSONB")


def downgrade() -> None:
    op.execute("ALTER TABLE bso.evidence_version DROP COLUMN source_licence")

"""init: PostGIS extensions and bso schema

Revision ID: 0001
Revises:
Create Date: 2026-11-30
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis_topology")
    op.execute("CREATE SCHEMA IF NOT EXISTS bso")


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS bso CASCADE")

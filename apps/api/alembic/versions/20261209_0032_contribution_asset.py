"""Sanitised image assets attached to a private draft (M08-S2, ADR A11).

Only the re-encoded output is stored (the original upload is never kept), so EXIF/GPS and any
embedded payload are gone. P0 keeps the bytes in Postgres: small (<= 4096 px, re-encoded), at most
a few per draft, delivered only through an authorised endpoint (shortcut: move to private object
storage if volume grows). Rows cascade with the contribution, so a discarded draft takes its images.

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-09
"""

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.contribution_asset (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            contribution_id UUID NOT NULL REFERENCES bso.contribution(id) ON DELETE CASCADE,
            media_type TEXT NOT NULL CHECK (media_type IN ('image/jpeg', 'image/png')),
            width INTEGER NOT NULL CHECK (width BETWEEN 1 AND 4096),
            height INTEGER NOT NULL CHECK (height BETWEEN 1 AND 4096),
            byte_size INTEGER NOT NULL CHECK (byte_size > 0),
            sha256 TEXT NOT NULL,
            alt_text TEXT NOT NULL CHECK (length(btrim(alt_text)) > 0 AND length(alt_text) <= 500),
            data BYTEA NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX contribution_asset_contribution ON bso.contribution_asset (contribution_id)")


def downgrade() -> None:
    op.execute("DROP TABLE bso.contribution_asset")

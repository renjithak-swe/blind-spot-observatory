"""external_sources: external_source and catalogue_item_snapshot tables

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-30
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.external_source (
            id                 UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            provider_name      TEXT        NOT NULL,
            catalogue_name     TEXT        NOT NULL,
            catalogue_endpoint TEXT        NOT NULL,
            collection_id      TEXT,
            licence_identifier TEXT,
            licence_url        TEXT,
            access_mode        TEXT        NOT NULL DEFAULT 'PUBLIC'
                CHECK (access_mode IN ('PUBLIC', 'AUTHENTICATED', 'RESTRICTED', 'UNKNOWN')),
            created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (provider_name, catalogue_name, catalogue_endpoint)
        )
    """)
    op.execute("""
        CREATE TABLE bso.catalogue_item_snapshot (
            id                 UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            external_source_id UUID        NOT NULL REFERENCES bso.external_source(id),
            external_item_id   TEXT        NOT NULL,
            snapshot_number    INTEGER     NOT NULL CHECK (snapshot_number > 0),
            retrieved_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            etag               TEXT,
            last_modified      TEXT,
            metadata           JSONB       NOT NULL,
            snapshot_checksum  TEXT,
            UNIQUE (external_source_id, external_item_id, snapshot_number)
        )
    """)
    op.execute("""
        CREATE INDEX idx_catalogue_snapshot_item
            ON bso.catalogue_item_snapshot (external_source_id, external_item_id, retrieved_at DESC)
    """)
    op.execute("""
        CREATE INDEX idx_catalogue_metadata
            ON bso.catalogue_item_snapshot USING GIN (metadata)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.idx_catalogue_metadata")
    op.execute("DROP INDEX IF EXISTS bso.idx_catalogue_snapshot_item")
    op.execute("DROP TABLE IF EXISTS bso.catalogue_item_snapshot")
    op.execute("DROP TABLE IF EXISTS bso.external_source")

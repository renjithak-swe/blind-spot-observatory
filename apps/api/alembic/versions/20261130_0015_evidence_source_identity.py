"""evidence_source_identity: add source identity columns to evidence and fix external_source unique key

Revision ID: 0015
Revises: 0014
Create Date: 2026-11-30
"""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # external_source: add collection_id to the unique constraint so two
    # collections on the same endpoint are distinct source rows.
    op.execute("""
        ALTER TABLE bso.external_source
            DROP CONSTRAINT external_source_provider_name_catalogue_name_catalogue_endp_key
    """)
    op.execute("""
        ALTER TABLE bso.external_source
            ADD CONSTRAINT external_source_identity
            UNIQUE (provider_name, catalogue_name, catalogue_endpoint, collection_id)
    """)

    # evidence: add nullable source identity columns so registration can do
    # INSERT … ON CONFLICT to find or create a row atomically.
    op.execute("""
        ALTER TABLE bso.evidence
            ADD COLUMN source_external_source_id UUID REFERENCES bso.external_source(id),
            ADD COLUMN source_external_item_id   TEXT
    """)
    # Partial unique index: NULLs are excluded by PG UNIQUE, so non-catalogue
    # evidence (no source) can coexist without constraint violations.
    op.execute("""
        CREATE UNIQUE INDEX uix_evidence_source_identity
            ON bso.evidence (source_external_source_id, source_external_item_id)
            WHERE source_external_source_id IS NOT NULL
              AND source_external_item_id IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.uix_evidence_source_identity")
    op.execute("""
        ALTER TABLE bso.evidence
            DROP COLUMN IF EXISTS source_external_source_id,
            DROP COLUMN IF EXISTS source_external_item_id
    """)
    op.execute("""
        ALTER TABLE bso.external_source
            DROP CONSTRAINT IF EXISTS external_source_identity
    """)
    op.execute("""
        ALTER TABLE bso.external_source
            ADD CONSTRAINT external_source_provider_name_catalogue_name_catalogue_endp_key
            UNIQUE (provider_name, catalogue_name, catalogue_endpoint)
    """)

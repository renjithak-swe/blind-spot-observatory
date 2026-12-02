"""evidence: evidence, acquisition, evidence_version, evidence_asset tables

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-30
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.evidence (
            id             UUID                 PRIMARY KEY DEFAULT gen_random_uuid(),
            title          TEXT                 NOT NULL,
            description    TEXT,
            evidence_kind  bso.evidence_kind    NOT NULL,
            epistemic_class bso.epistemic_class NOT NULL,
            review_state   bso.review_state     NOT NULL DEFAULT 'NOT_REVIEWED',
            created_at     TIMESTAMPTZ          NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE bso.acquisition (
            id                  UUID                        PRIMARY KEY DEFAULT gen_random_uuid(),
            platform            TEXT,
            instrument          TEXT,
            acquisition_start   TIMESTAMPTZ,
            acquisition_end     TIMESTAMPTZ,
            temporal_precision  TEXT,
            footprint           geometry(MultiPolygon, 4326),
            source_properties   JSONB NOT NULL DEFAULT '{}',
            created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
            CHECK (
                acquisition_end IS NULL
                OR acquisition_start IS NULL
                OR acquisition_end >= acquisition_start
            )
        )
    """)
    op.execute("""
        CREATE INDEX idx_acquisition_footprint
            ON bso.acquisition USING GIST (footprint)
    """)
    op.execute("""
        CREATE INDEX idx_acquisition_time
            ON bso.acquisition (acquisition_start, acquisition_end)
    """)
    op.execute("""
        CREATE TABLE bso.evidence_version (
            id                UUID               PRIMARY KEY DEFAULT gen_random_uuid(),
            evidence_id       UUID               NOT NULL REFERENCES bso.evidence(id),
            version_number    INTEGER            NOT NULL CHECK (version_number > 0),
            acquisition_id    UUID               REFERENCES bso.acquisition(id),
            source_snapshot_id UUID              REFERENCES bso.catalogue_item_snapshot(id),
            integrity_state   bso.integrity_state NOT NULL DEFAULT 'UNVERIFIED',
            version_description TEXT,
            created_at        TIMESTAMPTZ        NOT NULL DEFAULT now(),
            UNIQUE (evidence_id, version_number),
            UNIQUE (id, evidence_id)
        )
    """)
    op.execute("""
        CREATE INDEX idx_evidence_version_evidence
            ON bso.evidence_version (evidence_id, version_number DESC)
    """)
    op.execute("""
        CREATE TABLE bso.evidence_asset (
            id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            evidence_version_id UUID        NOT NULL REFERENCES bso.evidence_version(id),
            asset_key           TEXT        NOT NULL,
            media_type          TEXT,
            roles               TEXT[]      NOT NULL DEFAULT '{}',
            canonical_href      TEXT,
            storage_mode        TEXT        NOT NULL
                CHECK (storage_mode IN ('EXTERNAL_REFERENCE', 'MANAGED_COPY', 'GENERATED_ARTIFACT')),
            object_uri          TEXT,
            checksum_algorithm  TEXT,
            checksum_value      TEXT,
            etag                TEXT,
            last_modified       TEXT,
            access_policy       JSONB       NOT NULL DEFAULT '{}',
            asset_metadata      JSONB       NOT NULL DEFAULT '{}',
            created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
            CHECK (storage_mode = 'EXTERNAL_REFERENCE' OR object_uri IS NOT NULL),
            UNIQUE (evidence_version_id, asset_key),
            UNIQUE (id, evidence_version_id)
        )
    """)
    op.execute("""
        CREATE INDEX idx_evidence_asset_version
            ON bso.evidence_asset (evidence_version_id)
    """)
    op.execute("""
        CREATE INDEX idx_evidence_asset_metadata
            ON bso.evidence_asset USING GIN (asset_metadata)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.idx_evidence_asset_metadata")
    op.execute("DROP INDEX IF EXISTS bso.idx_evidence_asset_version")
    op.execute("DROP TABLE IF EXISTS bso.evidence_asset")
    op.execute("DROP INDEX IF EXISTS bso.idx_evidence_version_evidence")
    op.execute("DROP TABLE IF EXISTS bso.evidence_version")
    op.execute("DROP INDEX IF EXISTS bso.idx_acquisition_time")
    op.execute("DROP INDEX IF EXISTS bso.idx_acquisition_footprint")
    op.execute("DROP TABLE IF EXISTS bso.acquisition")
    op.execute("DROP TABLE IF EXISTS bso.evidence")

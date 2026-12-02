"""annotations: spatial/temporal/dataset/processing annotations per investigation.

Revision ID: 0018
Revises: 0017
Create Date: 2026-11-30
"""

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.annotation (
            id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id    UUID            NOT NULL REFERENCES bso.investigation(id),
            annotation_type     TEXT            NOT NULL
                CHECK (annotation_type IN ('SPATIAL','TEMPORAL','WHOLE_DATASET','PROCESSING')),
            epistemic_class     bso.epistemic_class NOT NULL DEFAULT 'EMPIRICAL',
            description         TEXT            NOT NULL,
            geometry            GEOMETRY(Geometry, 4326),
            temporal_start      TIMESTAMPTZ,
            temporal_end        TIMESTAMPTZ,
            evidence_version_id UUID            REFERENCES bso.evidence_version(id),
            created_at          TIMESTAMPTZ     NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX ix_annotation_investigation
            ON bso.annotation (investigation_id, created_at DESC)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bso.annotation")

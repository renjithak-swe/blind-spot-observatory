"""comparison: comparison_assessment, comparison_input, disagreement

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-30
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.comparison_assessment (
            id                           UUID                      PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id             UUID                      NOT NULL REFERENCES bso.investigation(id),
            purpose                      TEXT                      NOT NULL,
            suitability                  bso.comparison_suitability NOT NULL,
            temporal_assessment          JSONB                     NOT NULL,
            spatial_assessment           JSONB                     NOT NULL,
            spectral_assessment          JSONB                     NOT NULL,
            processing_assessment        JSONB                     NOT NULL,
            quality_assessment           JSONB                     NOT NULL,
            measurement_support_assessment JSONB                   NOT NULL,
            rationale                    TEXT                      NOT NULL,
            assessment_method            TEXT,
            assessment_version           TEXT,
            created_at                   TIMESTAMPTZ               NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX idx_comparison_assessment_investigation
            ON bso.comparison_assessment (investigation_id)
    """)
    op.execute("""
        CREATE TABLE bso.comparison_input (
            comparison_assessment_id UUID NOT NULL REFERENCES bso.comparison_assessment(id),
            evidence_version_id      UUID NOT NULL REFERENCES bso.evidence_version(id),
            input_role               TEXT,
            PRIMARY KEY (comparison_assessment_id, evidence_version_id)
        )
    """)
    op.execute("""
        CREATE TABLE bso.disagreement (
            id                       UUID                   PRIMARY KEY DEFAULT gen_random_uuid(),
            comparison_assessment_id UUID                   NOT NULL REFERENCES bso.comparison_assessment(id),
            disagreement_type        bso.disagreement_type  NOT NULL,
            status                   TEXT                   NOT NULL DEFAULT 'IDENTIFIED'
                CHECK (status IN (
                    'IDENTIFIED', 'UNDER_ASSESSMENT', 'UNRESOLVED', 'PARTIALLY_RECONCILED',
                    'CORROBORATED', 'CONTEXTUAL_DIFFERENCE', 'COMPARISON_INVALIDATED'
                )),
            metric_results           JSONB                  NOT NULL DEFAULT '{}',
            spatial_difference_uri   TEXT,
            interpretation           TEXT,
            created_at               TIMESTAMPTZ            NOT NULL DEFAULT now(),
            updated_at               TIMESTAMPTZ            NOT NULL DEFAULT now()
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bso.disagreement")
    op.execute("DROP TABLE IF EXISTS bso.comparison_input")
    op.execute("DROP INDEX IF EXISTS bso.idx_comparison_assessment_investigation")
    op.execute("DROP TABLE IF EXISTS bso.comparison_assessment")

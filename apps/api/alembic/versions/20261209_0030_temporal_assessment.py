"""Persisted summary of each temporal-availability assessment (M06/M07 recommendation input).

The assessment itself stays a stateless, server-computed answer (D-M06-2). This stores only what the
server computed (never a client-posted result) so that ways-of-knowing recommendations can use the
latest gap finding and say when it was retrieved. Append-only.

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-09
"""

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.temporal_assessment (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id UUID NOT NULL REFERENCES bso.investigation(id) ON DELETE CASCADE,
            aoi_version_id UUID NOT NULL,
            trace_id TEXT NOT NULL,
            retrieved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            provider TEXT NOT NULL,
            collection TEXT NOT NULL,
            outcome TEXT NOT NULL CHECK (outcome IN ('complete','truncated','no_matches','provider_failure')),
            window_start TIMESTAMPTZ NOT NULL,
            window_end TIMESTAMPTZ NOT NULL,
            policy_id TEXT,
            gap_status TEXT NOT NULL,
            gap_count INTEGER,
            longest_gap_days INTEGER
        )
    """)
    op.execute("CREATE INDEX temporal_assessment_inv ON bso.temporal_assessment (investigation_id, retrieved_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE bso.temporal_assessment")

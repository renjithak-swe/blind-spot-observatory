"""investigation_evidence: many-to-many link between investigations and evidence

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-30
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.investigation_evidence (
            investigation_id     UUID        NOT NULL REFERENCES bso.investigation(id),
            evidence_id          UUID        NOT NULL REFERENCES bso.evidence(id),
            relationship_context TEXT,
            added_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (investigation_id, evidence_id)
        )
    """)
    op.execute("""
        CREATE INDEX idx_investigation_evidence_evidence
            ON bso.investigation_evidence (evidence_id)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.idx_investigation_evidence_evidence")
    op.execute("DROP TABLE IF EXISTS bso.investigation_evidence")

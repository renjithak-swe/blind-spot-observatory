"""Explicit relationships between contributions (M12, Knowledge Constellation).

A relationship exists only because a contributor stated it; nothing is inferred. It is shown only
while both ends are visible to the viewer.

Revision ID: 0035
Revises: 0034
Create Date: 2026-12-09
"""

from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.contribution_relation (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id UUID NOT NULL REFERENCES bso.investigation(id),
            from_contribution_id UUID NOT NULL REFERENCES bso.contribution(id),
            to_contribution_id UUID NOT NULL REFERENCES bso.contribution(id),
            relation_type TEXT NOT NULL CHECK (relation_type IN ('SUPPORTS', 'CHALLENGES', 'CONTEXTUALIZES', 'EXTENDS', 'RAISES_QUESTION')),
            rationale TEXT NOT NULL CHECK (length(btrim(rationale)) BETWEEN 1 AND 1000),
            created_by_actor_id UUID NOT NULL REFERENCES bso.actor(id),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CHECK (from_contribution_id <> to_contribution_id),
            UNIQUE (from_contribution_id, to_contribution_id, relation_type)
        )
    """)
    op.execute("CREATE INDEX contribution_relation_inv ON bso.contribution_relation (investigation_id)")


def downgrade() -> None:
    op.execute("DROP TABLE bso.contribution_relation")

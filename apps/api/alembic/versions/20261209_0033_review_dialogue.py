"""Review dialogue: append-only messages between a contributor and scoped reviewers/stewards (M09-S1).

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-09
"""

from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.review_message (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            contribution_id UUID NOT NULL REFERENCES bso.contribution(id),
            author_actor_id UUID NOT NULL REFERENCES bso.actor(id),
            author_role TEXT NOT NULL CHECK (author_role IN ('CONTRIBUTOR', 'REVIEWER', 'STEWARD')),
            body TEXT NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 4000),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX review_message_contribution ON bso.review_message (contribution_id, created_at)")
    op.execute("CREATE TRIGGER trg_immutable_review_message BEFORE UPDATE ON bso.review_message FOR EACH ROW EXECUTE FUNCTION bso.reject_update()")


def downgrade() -> None:
    op.execute("DROP TABLE bso.review_message")

"""Proposal collaborators and discussion (M11, Screens 12B/12C).

Revision ID: 0034
Revises: 0033
Create Date: 2026-12-09
"""

from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.proposal_participant (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            proposal_id UUID NOT NULL REFERENCES bso.observation_proposal(id),
            actor_id UUID NOT NULL REFERENCES bso.actor(id),
            joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            left_at TIMESTAMPTZ
        )
    """)
    op.execute("CREATE UNIQUE INDEX uq_proposal_participant_active ON bso.proposal_participant (proposal_id, actor_id) WHERE left_at IS NULL")
    op.execute("""
        CREATE TABLE bso.proposal_comment (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            proposal_id UUID NOT NULL REFERENCES bso.observation_proposal(id),
            author_actor_id UUID NOT NULL REFERENCES bso.actor(id),
            body TEXT NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 4000),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX proposal_comment_proposal ON bso.proposal_comment (proposal_id, created_at)")
    op.execute("CREATE TRIGGER trg_immutable_proposal_comment BEFORE UPDATE ON bso.proposal_comment FOR EACH ROW EXECUTE FUNCTION bso.reject_update()")


def downgrade() -> None:
    op.execute("DROP TABLE bso.proposal_comment")
    op.execute("DROP TABLE bso.proposal_participant")

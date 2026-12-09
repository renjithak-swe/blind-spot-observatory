"""Private contribution drafts: revisions, optimistic concurrency, submission digest (M08-S1).

`contribution.revision` is the current revision (compare-and-set on save); `contribution_revision`
keeps every saved revision (append-only). Drafts have no consent record: nothing is disclosable until
the person chooses (deny by default). `submitted_digest` fixes exactly what was submitted.

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-09
"""

from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE bso.contribution
            ADD COLUMN revision INTEGER NOT NULL DEFAULT 1 CHECK (revision > 0),
            ADD COLUMN submitted_digest TEXT,
            ADD COLUMN submitted_at TIMESTAMPTZ
    """)
    op.execute("""
        CREATE TABLE bso.contribution_revision (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            contribution_id UUID NOT NULL REFERENCES bso.contribution(id) ON DELETE CASCADE,
            revision_number INTEGER NOT NULL CHECK (revision_number > 0),
            content JSONB NOT NULL,
            saved_by_actor_id UUID REFERENCES bso.actor(id),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (contribution_id, revision_number)
        )
    """)
    op.execute("""
        INSERT INTO bso.contribution_revision (contribution_id, revision_number, content, saved_by_actor_id, created_at)
        SELECT id, 1, content, owner_actor_id, created_at FROM bso.contribution
    """)


def downgrade() -> None:
    op.execute("DROP TABLE bso.contribution_revision")
    op.execute("ALTER TABLE bso.contribution DROP COLUMN revision, DROP COLUMN submitted_digest, DROP COLUMN submitted_at")

"""Guest -> signed-in handoff drafts (M03-S2, T31).

A guest's selected area, kept server-side for at most 15 minutes and referenced only by an
HttpOnly cookie (never a URL). It becomes claimable by exactly one account, the one that completes
the sign-in started from the handoff; any other sign-in or a sign-out discards it.

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-08
"""

from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.handoff_draft (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            token_hash BYTEA NOT NULL UNIQUE,
            geometry JSONB NOT NULL,
            label TEXT NOT NULL CHECK (length(label) <= 200),
            region TEXT NOT NULL DEFAULT '' CHECK (length(region) <= 200),
            revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
            status TEXT NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING', 'BOUND', 'CLAIMED', 'DISCARDED')),
            login_state_hash BYTEA,
            bound_actor_id UUID REFERENCES bso.actor(id),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            expires_at TIMESTAMPTZ NOT NULL,
            CHECK ((status = 'BOUND') = (bound_actor_id IS NOT NULL) OR status IN ('CLAIMED', 'DISCARDED'))
        )
    """)
    op.execute("CREATE INDEX handoff_draft_expires_at ON bso.handoff_draft (expires_at)")


def downgrade() -> None:
    op.execute("DROP TABLE bso.handoff_draft")

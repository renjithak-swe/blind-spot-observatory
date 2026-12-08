"""M01-S1: application-owned identity, grants, membership, reviewer assignments, ownership.

Additive only. Existing rows keep NULL owners: legacy data is quarantined by policy
(readable by a global steward only), never auto-assigned an owner.

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-08
"""

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

# (table, column) pairs that record which actor wrote a row.
_OWNER_COLUMNS = [
    ("investigation", "owner_actor_id"),
    ("contribution", "owner_actor_id"),
    ("annotation", "owner_actor_id"),
    ("observation_proposal", "owner_actor_id"),
    ("review", "reviewer_actor_id"),
    ("withdrawal_request", "requested_by_actor_id"),
]


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.actor (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            display_name TEXT NOT NULL CHECK (length(display_name) BETWEEN 1 AND 120),
            status TEXT NOT NULL DEFAULT 'ACTIVE'
                CHECK (status IN ('ACTIVE', 'SUSPENDED', 'DEACTIVATED')),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            deactivated_at TIMESTAMPTZ
        )
    """)
    op.execute("""
        CREATE TABLE bso.actor_identity (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            actor_id UUID NOT NULL REFERENCES bso.actor(id),
            issuer TEXT NOT NULL CHECK (length(issuer) BETWEEN 1 AND 512),
            subject TEXT NOT NULL CHECK (length(subject) BETWEEN 1 AND 255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (issuer, subject)
        )
    """)
    op.execute("""
        CREATE TABLE bso.actor_perspective (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            actor_id UUID NOT NULL REFERENCES bso.actor(id),
            perspective TEXT NOT NULL CHECK (length(perspective) BETWEEN 1 AND 200),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE bso.role_grant (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            actor_id UUID NOT NULL REFERENCES bso.actor(id),
            role TEXT NOT NULL CHECK (role IN ('STEWARD')),
            scope_investigation_id UUID REFERENCES bso.investigation(id),
            granted_by_actor_id UUID REFERENCES bso.actor(id),
            granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            revoked_at TIMESTAMPTZ
        )
    """)
    op.execute("""
        CREATE TABLE bso.investigation_membership (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id UUID NOT NULL REFERENCES bso.investigation(id) ON DELETE CASCADE,
            actor_id UUID NOT NULL REFERENCES bso.actor(id),
            role TEXT NOT NULL CHECK (role IN ('EDITOR', 'VIEWER')),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            revoked_at TIMESTAMPTZ
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_membership_active
            ON bso.investigation_membership (investigation_id, actor_id) WHERE revoked_at IS NULL
    """)
    op.execute("""
        CREATE TABLE bso.reviewer_assignment (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            actor_id UUID NOT NULL REFERENCES bso.actor(id),
            investigation_id UUID NOT NULL REFERENCES bso.investigation(id) ON DELETE CASCADE,
            reviewer_role TEXT NOT NULL CHECK (length(reviewer_role) BETWEEN 1 AND 100),
            assigned_by_actor_id UUID REFERENCES bso.actor(id),
            valid_from TIMESTAMPTZ NOT NULL DEFAULT now(),
            valid_until TIMESTAMPTZ,
            revoked_at TIMESTAMPTZ,
            CHECK (valid_until IS NULL OR valid_until > valid_from)
        )
    """)
    op.execute("CREATE INDEX idx_reviewer_assignment_actor ON bso.reviewer_assignment (actor_id, investigation_id)")
    op.execute("CREATE INDEX idx_role_grant_actor ON bso.role_grant (actor_id) WHERE revoked_at IS NULL")
    for table, column in _OWNER_COLUMNS:
        op.execute(f"ALTER TABLE bso.{table} ADD COLUMN {column} UUID REFERENCES bso.actor(id)")
        op.execute(f"CREATE INDEX idx_{table}_{column} ON bso.{table} ({column})")


def downgrade() -> None:
    for table, column in reversed(_OWNER_COLUMNS):
        op.execute(f"ALTER TABLE bso.{table} DROP COLUMN IF EXISTS {column}")
    for t in ("reviewer_assignment", "investigation_membership", "role_grant",
              "actor_perspective", "actor_identity", "actor"):
        op.execute(f"DROP TABLE IF EXISTS bso.{t}")

"""M01-S4: server-side sessions for the OIDC backend-for-frontend.

- auth_session: one row per browser session. Only the SHA-256 of the cookie value is stored,
  so a database read cannot be replayed as a cookie. Revocable (logout, account disabling).
- oidc_login_transaction: state, nonce and PKCE verifier of a login in progress, keyed by the
  SHA-256 of the state. Single use (deleted on callback), expires after minutes.
No provider token is stored anywhere: the BFF keeps only its own session.

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-08
"""

from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.auth_session (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            token_hash BYTEA NOT NULL UNIQUE CHECK (length(token_hash) = 32),
            actor_id UUID NOT NULL REFERENCES bso.actor(id),
            issuer TEXT NOT NULL CHECK (length(issuer) BETWEEN 1 AND 512),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            expires_at TIMESTAMPTZ NOT NULL,
            revoked_at TIMESTAMPTZ,
            revoked_reason TEXT CHECK (revoked_reason IN ('LOGOUT', 'ROTATED', 'ACCOUNT_DISABLED', 'ADMIN'))
        )
    """)
    op.execute("CREATE INDEX idx_auth_session_actor ON bso.auth_session (actor_id) WHERE revoked_at IS NULL")
    op.execute("""
        CREATE TABLE bso.oidc_login_transaction (
            state_hash BYTEA PRIMARY KEY CHECK (length(state_hash) = 32),
            nonce TEXT NOT NULL,
            code_verifier TEXT NOT NULL,
            return_to TEXT NOT NULL CHECK (length(return_to) BETWEEN 1 AND 512),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            expires_at TIMESTAMPTZ NOT NULL
        )
    """)


def downgrade() -> None:
    # Sessions and pending logins are disposable: dropping them signs everyone out.
    op.execute("DROP TABLE bso.oidc_login_transaction")
    op.execute("DROP TABLE bso.auth_session")

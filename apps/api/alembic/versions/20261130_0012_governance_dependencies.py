"""governance_dependencies: governance_dependency and withdrawal_request

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-30
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Polymorphic dependency table: application must validate source/dependent types.
    # For critical dependencies, explicit FK tables should be used instead.
    op.execute("""
        CREATE TABLE bso.governance_dependency (
            id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            source_type     TEXT        NOT NULL,
            source_id       UUID        NOT NULL,
            dependent_type  TEXT        NOT NULL,
            dependent_id    UUID        NOT NULL,
            dependency_type TEXT        NOT NULL
                CHECK (dependency_type IN (
                    'CONTAINS_RESTRICTED_INFORMATION', 'DERIVED_FROM_RESTRICTED_SOURCE',
                    'DISCLOSES_LOCATION_OF', 'USES_UNDER_CONSENT', 'REQUIRES_REASSESSMENT'
                )),
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (source_type, source_id, dependent_type, dependent_id, dependency_type)
        )
    """)
    op.execute("""
        CREATE INDEX idx_governance_dependency_source
            ON bso.governance_dependency (source_type, source_id)
    """)
    op.execute("""
        CREATE INDEX idx_governance_dependency_dependent
            ON bso.governance_dependency (dependent_type, dependent_id)
    """)
    op.execute("""
        CREATE TABLE bso.withdrawal_request (
            id                 UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            contribution_id    UUID        NOT NULL REFERENCES bso.contribution(id),
            requested_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            reason_category    TEXT
                CHECK (reason_category IN (
                    'CONSENT_WITHDRAWN', 'PERSONAL_DATA', 'INCORRECT_DATA',
                    'RIGHTS_CONFLICT', 'SAFETY_CONCERN', 'OTHER'
                )),
            containment_status TEXT        NOT NULL DEFAULT 'PENDING'
                CHECK (containment_status IN (
                    'PENDING', 'CONTAINED', 'PARTIALLY_CONTAINED', 'FAILED'
                )),
            stewardship_decision TEXT
                CHECK (stewardship_decision IN (
                    'REDACT', 'RESTRICT', 'DELETE', 'DEFER', 'REJECT_REQUEST'
                )),
            completed_at       TIMESTAMPTZ,
            notes              TEXT
        )
    """)
    op.execute("""
        CREATE INDEX idx_withdrawal_contribution
            ON bso.withdrawal_request (contribution_id)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.idx_withdrawal_contribution")
    op.execute("DROP TABLE IF EXISTS bso.withdrawal_request")
    op.execute("DROP INDEX IF EXISTS bso.idx_governance_dependency_dependent")
    op.execute("DROP INDEX IF EXISTS bso.idx_governance_dependency_source")
    op.execute("DROP TABLE IF EXISTS bso.governance_dependency")

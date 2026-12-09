"""enum_types: domain enum types in bso schema

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-30
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TYPE bso.epistemic_class AS ENUM (
            'EMPIRICAL', 'INFERRED', 'SITUATED', 'SPECULATIVE'
        )
    """)
    op.execute("""
        CREATE TYPE bso.review_state AS ENUM (
            'NOT_REVIEWED', 'UNDER_REVIEW', 'REVIEWED', 'DISPUTED', 'WITHDRAWN'
        )
    """)
    op.execute("""
        CREATE TYPE bso.evidence_kind AS ENUM (
            'SOURCE_OBSERVATION', 'FIELD_OBSERVATION', 'DERIVED_PRODUCT', 'DOCUMENT', 'OTHER'
        )
    """)
    op.execute("""
        CREATE TYPE bso.integrity_state AS ENUM (
            'VERIFIED_CHECKSUM', 'PROVIDER_VERSION_ONLY', 'UNVERIFIED', 'UNAVAILABLE'
        )
    """)
    op.execute("""
        CREATE TYPE bso.processing_job_state AS ENUM (
            'QUEUED', 'RUNNING', 'RETRY_WAIT', 'SUCCEEDED', 'FAILED',
            'CANCEL_REQUESTED', 'CANCELLED', 'BLOCKED'
        )
    """)
    op.execute("""
        CREATE TYPE bso.processing_attempt_state AS ENUM (
            'RUNNING', 'SUCCEEDED', 'FAILED', 'ABANDONED', 'CANCELLED'
        )
    """)
    op.execute("""
        CREATE TYPE bso.comparison_suitability AS ENUM (
            'DIRECT', 'TRANSFORMED', 'CONDITIONAL', 'UNSUITABLE'
        )
    """)
    op.execute("""
        CREATE TYPE bso.disagreement_type AS ENUM (
            'SENSOR_DISAGREEMENT', 'PROCESSING_DISAGREEMENT',
            'EVIDENCE_INTERPRETATION_DISAGREEMENT'
        )
    """)


def downgrade() -> None:
    op.execute("DROP TYPE IF EXISTS bso.disagreement_type")
    op.execute("DROP TYPE IF EXISTS bso.comparison_suitability")
    op.execute("DROP TYPE IF EXISTS bso.processing_attempt_state")
    op.execute("DROP TYPE IF EXISTS bso.processing_job_state")
    op.execute("DROP TYPE IF EXISTS bso.integrity_state")
    op.execute("DROP TYPE IF EXISTS bso.evidence_kind")
    op.execute("DROP TYPE IF EXISTS bso.review_state")
    op.execute("DROP TYPE IF EXISTS bso.epistemic_class")

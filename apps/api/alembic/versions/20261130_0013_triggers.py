"""triggers: immutability and updated_at triggers

Revision ID: 0013
Revises: 0012
Create Date: 2026-11-30
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

_IMMUTABLE_TABLES = [
    ("trg_immutable_processing_experiment", "bso.processing_experiment"),
    ("trg_immutable_evidence_version", "bso.evidence_version"),
    ("trg_immutable_evidence_asset", "bso.evidence_asset"),
    ("trg_immutable_catalogue_snapshot", "bso.catalogue_item_snapshot"),
    ("trg_immutable_processing_manifest", "bso.processing_manifest"),
    ("trg_immutable_review", "bso.review"),
]

_UPDATED_AT_TABLES = [
    ("trg_updated_at_investigation", "bso.investigation"),
    ("trg_updated_at_processing_job", "bso.processing_job"),
    ("trg_updated_at_disagreement", "bso.disagreement"),
    ("trg_updated_at_claim", "bso.claim"),
    ("trg_updated_at_contribution", "bso.contribution"),
]


def upgrade() -> None:
    op.execute("""
        CREATE OR REPLACE FUNCTION bso.reject_update()
        RETURNS TRIGGER LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Updates are not permitted on %.%',
                TG_TABLE_SCHEMA, TG_TABLE_NAME;
        END;
        $$
    """)
    for trigger_name, table in _IMMUTABLE_TABLES:
        op.execute(f"""
            CREATE TRIGGER {trigger_name}
                BEFORE UPDATE ON {table}
                FOR EACH ROW EXECUTE FUNCTION bso.reject_update()
        """)

    op.execute("""
        CREATE OR REPLACE FUNCTION bso.set_updated_at()
        RETURNS TRIGGER LANGUAGE plpgsql AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$
    """)
    for trigger_name, table in _UPDATED_AT_TABLES:
        op.execute(f"""
            CREATE TRIGGER {trigger_name}
                BEFORE UPDATE ON {table}
                FOR EACH ROW EXECUTE FUNCTION bso.set_updated_at()
        """)


def downgrade() -> None:
    for trigger_name, table in reversed(_UPDATED_AT_TABLES):
        op.execute(f"DROP TRIGGER IF EXISTS {trigger_name} ON {table}")
    op.execute("DROP FUNCTION IF EXISTS bso.set_updated_at()")

    for trigger_name, table in reversed(_IMMUTABLE_TABLES):
        op.execute(f"DROP TRIGGER IF EXISTS {trigger_name} ON {table}")
    op.execute("DROP FUNCTION IF EXISTS bso.reject_update()")

"""M01-S3: scope evidence versions to the investigation that registered them.

Evidence rows are shared catalogue identities, deduplicated across investigations, but each
registration creates its own version, carrying that investigation's notes and assets. Visibility
and linking are now decided per version through this append-only link table; evidence_version
rows (immutable) are not touched.

Backfill, fail-closed: a legacy version is linked to an investigation only when that is certain
(the evidence belongs to exactly one investigation, or exactly one investigation's evidence
link was written in the same transaction as the version: equal now() timestamps). Any other
legacy version is linked to nothing and is visible to no one; the count is printed.

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-08
"""

import os

from alembic import op
from sqlalchemy import text

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.investigation_evidence_version (
            investigation_id    UUID        NOT NULL REFERENCES bso.investigation(id),
            evidence_version_id UUID        NOT NULL REFERENCES bso.evidence_version(id),
            added_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (investigation_id, evidence_version_id)
        )
    """)
    op.execute("""
        CREATE INDEX idx_investigation_evidence_version_version
            ON bso.investigation_evidence_version (evidence_version_id)
    """)
    op.execute("""
        INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id, added_at)
        SELECT ie.investigation_id, v.id, v.created_at
        FROM bso.evidence_version v
        JOIN bso.investigation_evidence ie ON ie.evidence_id = v.evidence_id
        WHERE (SELECT count(*) FROM bso.investigation_evidence x WHERE x.evidence_id = v.evidence_id) = 1
           OR (ie.added_at = v.created_at
               AND (SELECT count(*) FROM bso.investigation_evidence x
                    WHERE x.evidence_id = v.evidence_id AND x.added_at = v.created_at) = 1)
        ON CONFLICT DO NOTHING
    """)
    orphans = op.get_bind().execute(text("""
        SELECT count(*) FROM bso.evidence_version v
        WHERE NOT EXISTS (SELECT 1 FROM bso.investigation_evidence_version l WHERE l.evidence_version_id = v.id)
    """)).scalar_one()
    if orphans:
        print(f"0021: {orphans} legacy evidence versions have no certain investigation; visible to no one")


def downgrade() -> None:
    if os.environ.get("BSO_ALLOW_DESTRUCTIVE_DOWNGRADE") != "1":
        n = op.get_bind().execute(text("SELECT count(*) FROM bso.investigation_evidence_version")).scalar_one()
        if n:
            raise RuntimeError(
                f"refusing to downgrade 0021: {n} version links exist; set BSO_ALLOW_DESTRUCTIVE_DOWNGRADE=1 to drop them"
            )
    op.execute("DROP TABLE IF EXISTS bso.investigation_evidence_version")

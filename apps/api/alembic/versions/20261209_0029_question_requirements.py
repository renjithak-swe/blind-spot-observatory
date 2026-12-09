"""Optional structured requirements on a question version (M07, Question Lab).

The person's own wording stays in `question_text`, untouched; requirements (place, time, observable
property, scale, missing evidence) are optional, never required, and never rewrite the wording.
A change is a new version row, so earlier wording and requirements remain.

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-09
"""

from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE bso.investigation_question
            ADD COLUMN requirements JSONB
            CHECK (requirements IS NULL OR jsonb_typeof(requirements) = 'object')
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE bso.investigation_question DROP COLUMN requirements")

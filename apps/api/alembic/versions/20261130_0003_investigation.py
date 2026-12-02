"""investigation: investigation, question, and area_of_interest tables

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.investigation (
            id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            slug        TEXT        NOT NULL UNIQUE,
            title       TEXT        NOT NULL,
            description TEXT,
            status      TEXT        NOT NULL DEFAULT 'DRAFT'
                CHECK (status IN ('DRAFT', 'ACTIVE', 'UNDER_REVIEW', 'ARCHIVED')),
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE bso.investigation_question (
            id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id UUID        NOT NULL REFERENCES bso.investigation(id),
            question_text    TEXT        NOT NULL,
            purpose          TEXT,
            version_number   INTEGER     NOT NULL CHECK (version_number > 0),
            created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (investigation_id, version_number)
        )
    """)
    op.execute("""
        CREATE TABLE bso.area_of_interest (
            id               UUID                      PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id UUID                      NOT NULL REFERENCES bso.investigation(id),
            version_number   INTEGER                   NOT NULL CHECK (version_number > 0),
            name             TEXT                      NOT NULL,
            geometry         geometry(MultiPolygon, 4326) NOT NULL,
            boundary_source  TEXT,
            boundary_method  TEXT,
            boundary_notes   TEXT,
            created_at       TIMESTAMPTZ               NOT NULL DEFAULT now(),
            UNIQUE (investigation_id, version_number),
            CHECK (NOT ST_IsEmpty(geometry)),
            CHECK (ST_IsValid(geometry))
        )
    """)
    op.execute("""
        CREATE INDEX idx_aoi_geometry
            ON bso.area_of_interest USING GIST (geometry)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.idx_aoi_geometry")
    op.execute("DROP TABLE IF EXISTS bso.area_of_interest")
    op.execute("DROP TABLE IF EXISTS bso.investigation_question")
    op.execute("DROP TABLE IF EXISTS bso.investigation")

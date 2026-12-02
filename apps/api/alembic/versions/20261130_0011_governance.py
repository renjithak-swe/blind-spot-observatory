"""governance: contribution, consent_record, review, observation_proposal, link tables

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-30
"""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.contribution (
            id               UUID                 PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id UUID                 NOT NULL REFERENCES bso.investigation(id),
            contribution_type TEXT               NOT NULL
                CHECK (contribution_type IN (
                    'OBSERVATION', 'INTERPRETATION', 'CHALLENGE', 'PROPOSAL', 'NARRATIVE'
                )),
            epistemic_class  bso.epistemic_class  NOT NULL,
            review_state     bso.review_state     NOT NULL DEFAULT 'NOT_REVIEWED',
            status           TEXT                 NOT NULL DEFAULT 'DRAFT'
                CHECK (status IN (
                    'DRAFT', 'SUBMITTED', 'UNDER_REVIEW', 'ACCEPTED', 'NEEDS_REVISION',
                    'REJECTED', 'RESTRICTED', 'WITHDRAWAL_REQUESTED', 'WITHDRAWN',
                    'PARTIALLY_WITHDRAWN'
                )),
            content          JSONB                NOT NULL,
            created_at       TIMESTAMPTZ          NOT NULL DEFAULT now(),
            updated_at       TIMESTAMPTZ          NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX idx_contribution_investigation
            ON bso.contribution (investigation_id)
    """)
    op.execute("""
        CREATE TABLE bso.consent_record (
            id                       UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            contribution_id          UUID        NOT NULL REFERENCES bso.contribution(id),
            version_number           INTEGER     NOT NULL CHECK (version_number > 0),
            status                   TEXT        NOT NULL
                CHECK (status IN (
                    'PENDING', 'ACTIVE', 'EXPIRED', 'SUPERSEDED', 'WITHDRAWN', 'UNDER_REVIEW'
                )),
            permitted_purposes       TEXT[]      NOT NULL,
            permitted_audiences      TEXT[]      NOT NULL,
            attribution_policy       TEXT,
            spatial_precision_policy TEXT,
            redistribution_allowed   BOOLEAN     NOT NULL DEFAULT FALSE,
            derivative_use_allowed   BOOLEAN     NOT NULL DEFAULT FALSE,
            ai_processing_allowed    BOOLEAN     NOT NULL DEFAULT FALSE,
            valid_from               TIMESTAMPTZ,
            valid_until              TIMESTAMPTZ,
            consent_text_version     TEXT        NOT NULL,
            created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (contribution_id, version_number),
            CHECK (valid_until IS NULL OR valid_from IS NULL OR valid_until > valid_from)
        )
    """)
    # review is append-only; immutability trigger applied in migration 0013
    op.execute("""
        CREATE TABLE bso.review (
            id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            contribution_id UUID        NOT NULL REFERENCES bso.contribution(id),
            reviewer_role   TEXT        NOT NULL,
            outcome         TEXT        NOT NULL
                CHECK (outcome IN (
                    'ACCEPTED', 'NEEDS_REVISION', 'REJECTED', 'DISPUTED', 'RESTRICTED'
                )),
            rationale       TEXT        NOT NULL,
            reviewed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE bso.observation_proposal (
            id                        UUID                        PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id          UUID                        NOT NULL REFERENCES bso.investigation(id),
            originating_contribution_id UUID                      REFERENCES bso.contribution(id),
            originating_limitation_id   UUID                      REFERENCES bso.limitation(id),
            originating_disagreement_id UUID                      REFERENCES bso.disagreement(id),
            question                  TEXT                        NOT NULL,
            target_variables          JSONB                       NOT NULL,
            proposed_method           JSONB                       NOT NULL,
            proposed_spatial_scope    geometry(MultiPolygon, 4326),
            proposed_frequency        TEXT,
            proposed_duration         TEXT,
            equipment_or_source       TEXT,
            validation_requirements   TEXT,
            status                    TEXT                        NOT NULL DEFAULT 'PROPOSED'
                CHECK (status IN (
                    'PROPOSED', 'UNDER_REVIEW', 'ACCEPTED', 'REJECTED', 'DEFERRED', 'COMPLETED'
                )),
            created_at                TIMESTAMPTZ                 NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX idx_observation_proposal_scope
            ON bso.observation_proposal USING GIST (proposed_spatial_scope)
    """)
    op.execute("""
        CREATE TABLE bso.contribution_evidence_link (
            contribution_id     UUID NOT NULL REFERENCES bso.contribution(id),
            evidence_version_id UUID NOT NULL REFERENCES bso.evidence_version(id),
            relationship_type   TEXT NOT NULL
                CHECK (relationship_type IN (
                    'DESCRIBES', 'CHALLENGES', 'SUPPLEMENTS', 'CONTEXTUALIZES'
                )),
            rationale           TEXT,
            PRIMARY KEY (contribution_id, evidence_version_id, relationship_type)
        )
    """)
    # Tracks scientific lineage between evidence items outside the processing pipeline.
    op.execute("""
        CREATE TABLE bso.derived_from_link (
            derived_evidence_version_id UUID NOT NULL REFERENCES bso.evidence_version(id),
            source_evidence_version_id  UUID NOT NULL REFERENCES bso.evidence_version(id),
            derivation_method           TEXT,
            created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (derived_evidence_version_id, source_evidence_version_id),
            CHECK (derived_evidence_version_id <> source_evidence_version_id)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bso.derived_from_link")
    op.execute("DROP TABLE IF EXISTS bso.contribution_evidence_link")
    op.execute("DROP INDEX IF EXISTS bso.idx_observation_proposal_scope")
    op.execute("DROP TABLE IF EXISTS bso.observation_proposal")
    op.execute("DROP TABLE IF EXISTS bso.review")
    op.execute("DROP TABLE IF EXISTS bso.consent_record")
    op.execute("DROP INDEX IF EXISTS bso.idx_contribution_investigation")
    op.execute("DROP TABLE IF EXISTS bso.contribution")

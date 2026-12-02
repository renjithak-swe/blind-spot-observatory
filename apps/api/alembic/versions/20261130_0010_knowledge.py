"""knowledge: limitation, claim, and typed scientific link tables

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-30
"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bso.limitation (
            id                      UUID                        PRIMARY KEY DEFAULT gen_random_uuid(),
            limitation_type         TEXT                        NOT NULL,
            category                TEXT                        NOT NULL
                CHECK (category IN (
                    'OBSERVATION_AVAILABILITY', 'DETECTION_CAPABILITY',
                    'INTERPRETATION_CAPABILITY', 'PROCESSING', 'GOVERNANCE'
                )),
            description             TEXT                        NOT NULL,
            affected_area           geometry(MultiPolygon, 4326),
            temporal_start          TIMESTAMPTZ,
            temporal_end            TIMESTAMPTZ,
            detectability_assessment TEXT,
            assessment_method       TEXT,
            created_at              TIMESTAMPTZ                 NOT NULL DEFAULT now(),
            CHECK (
                temporal_end IS NULL
                OR temporal_start IS NULL
                OR temporal_end >= temporal_start
            )
        )
    """)
    op.execute("""
        CREATE INDEX idx_limitation_area
            ON bso.limitation USING GIST (affected_area)
    """)
    op.execute("""
        CREATE TABLE bso.claim (
            id              UUID                 PRIMARY KEY DEFAULT gen_random_uuid(),
            investigation_id UUID               NOT NULL REFERENCES bso.investigation(id),
            statement       TEXT                 NOT NULL,
            epistemic_class bso.epistemic_class  NOT NULL,
            review_state    bso.review_state     NOT NULL DEFAULT 'NOT_REVIEWED',
            scope_description TEXT,
            status          TEXT                 NOT NULL DEFAULT 'ACTIVE'
                CHECK (status IN ('ACTIVE', 'QUALIFIED', 'REQUIRES_REASSESSMENT', 'WITHDRAWN')),
            created_at      TIMESTAMPTZ          NOT NULL DEFAULT now(),
            updated_at      TIMESTAMPTZ          NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX idx_claim_investigation
            ON bso.claim (investigation_id)
    """)
    op.execute("""
        CREATE TABLE bso.claim_evidence_link (
            claim_id            UUID NOT NULL REFERENCES bso.claim(id),
            evidence_version_id UUID NOT NULL REFERENCES bso.evidence_version(id),
            relationship_type   TEXT NOT NULL
                CHECK (relationship_type IN (
                    'SUPPORTS', 'CHALLENGES', 'QUALIFIES', 'CONTEXTUALIZES', 'CORROBORATES'
                )),
            rationale           TEXT,
            PRIMARY KEY (claim_id, evidence_version_id, relationship_type)
        )
    """)
    op.execute("""
        CREATE TABLE bso.evidence_limitation_link (
            evidence_version_id UUID NOT NULL REFERENCES bso.evidence_version(id),
            limitation_id       UUID NOT NULL REFERENCES bso.limitation(id),
            rationale           TEXT,
            PRIMARY KEY (evidence_version_id, limitation_id)
        )
    """)
    op.execute("""
        CREATE TABLE bso.claim_disagreement_link (
            claim_id          UUID NOT NULL REFERENCES bso.claim(id),
            disagreement_id   UUID NOT NULL REFERENCES bso.disagreement(id),
            relationship_type TEXT NOT NULL
                CHECK (relationship_type IN ('CHALLENGED_BY', 'CORROBORATED_BY', 'QUALIFIED_BY')),
            rationale         TEXT,
            PRIMARY KEY (claim_id, disagreement_id, relationship_type)
        )
    """)
    # Generic typed relationship table for lower-criticality annotations.
    # Core scientific lineage uses explicit FK tables above.
    op.execute("""
        CREATE TABLE bso.domain_relationship (
            id                UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            subject_type      TEXT        NOT NULL,
            subject_id        UUID        NOT NULL,
            relationship_type TEXT        NOT NULL,
            object_type       TEXT        NOT NULL,
            object_id         UUID        NOT NULL,
            rationale         TEXT,
            created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
            CHECK (subject_id <> object_id)
        )
    """)
    op.execute("""
        CREATE INDEX idx_domain_relationship_subject
            ON bso.domain_relationship (subject_type, subject_id, relationship_type)
    """)
    op.execute("""
        CREATE INDEX idx_domain_relationship_object
            ON bso.domain_relationship (object_type, object_id, relationship_type)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS bso.idx_domain_relationship_object")
    op.execute("DROP INDEX IF EXISTS bso.idx_domain_relationship_subject")
    op.execute("DROP TABLE IF EXISTS bso.domain_relationship")
    op.execute("DROP TABLE IF EXISTS bso.claim_disagreement_link")
    op.execute("DROP TABLE IF EXISTS bso.evidence_limitation_link")
    op.execute("DROP TABLE IF EXISTS bso.claim_evidence_link")
    op.execute("DROP INDEX IF EXISTS bso.idx_claim_investigation")
    op.execute("DROP TABLE IF EXISTS bso.claim")
    op.execute("DROP INDEX IF EXISTS bso.idx_limitation_area")
    op.execute("DROP TABLE IF EXISTS bso.limitation")

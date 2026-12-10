"""Central authorization policy (M01-S2). Deny by default.

Every read and write of investigation-scoped data goes through this module. Lists filter in
SQL with the same predicates the single-object checks use, so counts, pagination and bbox
queries cannot see more than a direct lookup.

The 404 contract: an object the actor may not see answers exactly like a missing one
(404 "Not Found"); an object the actor may see but not change answers 403.

Kept independent (CLAUDE.md invariant 2): epistemic class, review state, publication status
and access permission are separate fields with separate checks. Nothing here reads epistemic
class, and review state never grants access.
"""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bso.auth import Actor

Principal = Actor | None  # None = guest (no or invalid credentials on an open route)


def not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Not Found")


def forbidden() -> HTTPException:
    return HTTPException(status_code=403, detail="Not permitted")


def params(actor: Principal) -> dict[str, Any]:
    """Bind parameters for the SQL predicates below. A guest matches no actor branch."""
    return {"p_actor": str(actor.id) if actor else None, "p_steward": bool(actor and actor.is_global_steward)}


def investigation_visible(i: str = "i") -> str:
    """SQL: the investigation row aliased `i` is visible to the bound actor.

    Owner, active member, reviewer inside an active assignment window, or global steward.
    A NULL owner (legacy, quarantined) never equals the actor, so only a steward sees it.
    """
    return f"""COALESCE((
        CAST(:p_steward AS boolean)
        OR {i}.owner_actor_id = CAST(:p_actor AS uuid)
        OR EXISTS (SELECT 1 FROM bso.investigation_membership m
                   WHERE m.investigation_id = {i}.id AND m.actor_id = CAST(:p_actor AS uuid)
                     AND m.revoked_at IS NULL)
        OR EXISTS (SELECT 1 FROM bso.reviewer_assignment r
                   WHERE r.investigation_id = {i}.id AND r.actor_id = CAST(:p_actor AS uuid)
                     AND r.revoked_at IS NULL AND r.valid_from <= now()
                     AND (r.valid_until IS NULL OR r.valid_until > now()))
    ), false)"""


# Contribution states hidden from everyone but the owner and a global steward. Withdrawal
# denies on request, not on decision (ARCHITECTURE §6.3: immediate logical deny).
# RESTRICTED has no defined audience yet, so it fails closed until M09 defines it.
HIDDEN_FROM_OTHERS = ("DRAFT", "RESTRICTED", "WITHDRAWAL_REQUESTED", "WITHDRAWN", "PARTIALLY_WITHDRAWN")
_HIDDEN_FROM_OTHERS = "(" + ", ".join(f"'{s}'" for s in HIDDEN_FROM_OTHERS) + ")"


def contribution_visible(c: str = "c") -> str:
    """SQL: the contribution row aliased `c` is visible to the bound actor.

    Owner: always. Global steward: anything but a DRAFT. Anyone else who can see the
    investigation: only non-hidden states with a current ACTIVE consent (latest version) unless
    it is consented for stewards only (then reviewers and stewards).
    """
    return f"""COALESCE((
        {c}.owner_actor_id = CAST(:p_actor AS uuid)
        OR (CAST(:p_steward AS boolean) AND {c}.status <> 'DRAFT')
        OR ({c}.status NOT IN {_HIDDEN_FROM_OTHERS}
            AND EXISTS (SELECT 1 FROM bso.investigation ci, bso.consent_record cr
                        WHERE ci.id = {c}.investigation_id AND cr.contribution_id = {c}.id
                          AND cr.status = 'ACTIVE'
                          AND (cr.valid_from IS NULL OR cr.valid_from <= now())
                          AND (cr.valid_until IS NULL OR cr.valid_until > now())
                          AND cr.version_number = (SELECT max(version_number) FROM bso.consent_record
                                                   WHERE contribution_id = {c}.id)
                          -- "Stewards only" (audiences only STEWARDS) hides it from ordinary members; a reviewer
                          -- on an active assignment still sees it. Older free-form audience names stay member-visible.
                          AND (NOT (cr.permitted_audiences <@ ARRAY['STEWARDS']::text[]
                                    AND cardinality(cr.permitted_audiences) > 0)
                               OR EXISTS (SELECT 1 FROM bso.reviewer_assignment r
                                          WHERE r.investigation_id = ci.id AND r.actor_id = CAST(:p_actor AS uuid)
                                            AND r.revoked_at IS NULL AND r.valid_from <= now()
                                            AND (r.valid_until IS NULL OR r.valid_until > now())))
                          AND {investigation_visible("ci")}))
    ), false)"""


def limitation_visible(lim: str = "l") -> str:
    """SQL: the limitation row aliased `lim` belongs to a visible investigation. Limitations with
    no investigation are served to no one until M04 defines evidence-level visibility."""
    return f"""COALESCE(EXISTS (SELECT 1 FROM bso.investigation li
                       WHERE li.id = {lim}.investigation_id AND {investigation_visible("li")}), false)"""


def evidence_visible(e: str = "e") -> str:
    """SQL: the evidence row aliased `e` is linked to at least one investigation the actor can
    see. Evidence is shared EO metadata, but which investigations use it is not public."""
    return f"""COALESCE(EXISTS (SELECT 1 FROM bso.investigation_evidence ie JOIN bso.investigation ei ON ei.id = ie.investigation_id
                       WHERE ie.evidence_id = {e}.id AND {investigation_visible("ei")}), false)"""


def evidence_version_visible(v: str = "v") -> str:
    """SQL: the evidence_version row aliased `v` was registered in an investigation the actor can
    see. Versions carry the registering investigation's notes and assets, so they are scoped per
    investigation even when the evidence identity is shared (migration 0021)."""
    return f"""COALESCE(EXISTS (SELECT 1 FROM bso.investigation_evidence_version iev JOIN bso.investigation vi ON vi.id = iev.investigation_id
                       WHERE iev.evidence_version_id = {v}.id AND {investigation_visible("vi")}), false)"""


async def require_evidence(db: AsyncSession, actor: Principal, evidence_id: UUID | str) -> None:
    ok = (await db.execute(
        text(f"SELECT 1 FROM bso.evidence e WHERE e.id = CAST(:id AS uuid) AND {evidence_visible('e')}"),
        {"id": str(evidence_id), **params(actor)},
    )).first()
    if ok is None:
        raise not_found()


async def require_evidence_version(db: AsyncSession, actor: Principal, version_id: UUID | str) -> None:
    ok = (await db.execute(
        text(f"""SELECT 1 FROM bso.evidence_version v
                 WHERE v.id = CAST(:id AS uuid) AND {evidence_version_visible('v')}"""),
        {"id": str(version_id), **params(actor)},
    )).first()
    if ok is None:
        raise not_found()


async def require_evidence_version_in(db: AsyncSession, version_id: UUID | str, investigation_id: UUID | str) -> None:
    """For links: the evidence version must have been registered in this investigation (422
    otherwise, identical for missing, hidden and foreign versions; no cross-investigation links)."""
    ok = (await db.execute(
        text("""SELECT 1 FROM bso.investigation_evidence_version
                WHERE evidence_version_id = CAST(:v AS uuid) AND investigation_id = CAST(:i AS uuid)"""),
        {"v": str(version_id), "i": str(investigation_id)},
    )).first()
    if ok is None:
        raise HTTPException(status_code=422, detail="evidence version is not part of this investigation")


async def require_evidence_pair_writable(
    db: AsyncSession, actor: Actor, first: UUID | str, second: UUID | str
) -> None:
    """Both evidence versions visible (404 otherwise) and registered together in one investigation
    the actor may write (403 otherwise): provenance links between shared evidence need a context."""
    await require_evidence_version(db, actor, first)
    await require_evidence_version(db, actor, second)
    ok = (await db.execute(
        text("""SELECT 1 FROM bso.investigation i
                JOIN bso.investigation_evidence_version a ON a.investigation_id = i.id AND a.evidence_version_id = CAST(:v1 AS uuid)
                JOIN bso.investigation_evidence_version b ON b.investigation_id = i.id AND b.evidence_version_id = CAST(:v2 AS uuid)
                WHERE (i.owner_actor_id = CAST(:p_actor AS uuid)
                   OR EXISTS (SELECT 1 FROM bso.investigation_membership m WHERE m.investigation_id = i.id
                              AND m.actor_id = CAST(:p_actor AS uuid) AND m.role = 'EDITOR' AND m.revoked_at IS NULL))
                LIMIT 1"""),
        {"v1": str(first), "v2": str(second), **params(actor)},
    )).first()
    if ok is None:
        raise forbidden()


Need = Literal["read", "write", "own"]


async def require_investigation(
    db: AsyncSession, actor: Principal, investigation_id: UUID | str, need: Need = "read", *, lock: bool = False
) -> None:
    """Raise 404 unless visible; 403 unless the actor may `write` (owner or EDITOR) or `own` it.

    `lock` takes FOR UPDATE on the investigation row (state changes under the request transaction).
    Lock rule: any code that revokes a membership, assignment or grant scoped to an investigation
    must first take FOR UPDATE on that investigation row, so it serializes with locked writes.
    """
    row = (
        await db.execute(
            text(f"""
                SELECT i.owner_actor_id = CAST(:p_actor AS uuid) AS is_owner,
                       EXISTS (SELECT 1 FROM bso.investigation_membership m
                               WHERE m.investigation_id = i.id AND m.actor_id = CAST(:p_actor AS uuid)
                                 AND m.revoked_at IS NULL AND m.role = 'EDITOR') AS is_editor
                FROM bso.investigation i
                WHERE i.id = CAST(:id AS uuid) AND {investigation_visible("i")}
                {"FOR UPDATE OF i" if lock else ""}
            """),
            {"id": str(investigation_id), **params(actor)},
        )
    ).one_or_none()
    if row is None:
        raise not_found()
    if need == "own" and not row.is_owner:
        raise forbidden()
    if need == "write" and not (row.is_owner or row.is_editor):
        raise forbidden()


async def require_contribution(
    db: AsyncSession, actor: Principal, contribution_id: UUID | str, need: Literal["read", "own"] = "read",
    *, lock: bool = False,
) -> UUID:
    """Raise 404 unless visible; 403 if `own` and the actor is not its owner. Returns its investigation id."""
    row = (
        await db.execute(
            text(f"""
                SELECT c.investigation_id, c.owner_actor_id = CAST(:p_actor AS uuid) AS is_owner
                FROM bso.contribution c
                WHERE c.id = CAST(:id AS uuid) AND {contribution_visible("c")}
                {"FOR UPDATE OF c" if lock else ""}
            """),
            {"id": str(contribution_id), **params(actor)},
        )
    ).one_or_none()
    if row is None:
        raise not_found()
    if need == "own" and not row.is_owner:
        raise forbidden()
    return UUID(str(row.investigation_id))


async def reviewer_role(db: AsyncSession, actor: Actor, investigation_id: UUID | str) -> str:
    """The reviewer role label from the actor's active assignment on this investigation; 403 if none.

    The label is never taken from the request (C2). Stewardship alone is not an assignment.
    """
    role = (
        await db.execute(
            text("""
                SELECT reviewer_role FROM bso.reviewer_assignment
                WHERE investigation_id = CAST(:inv AS uuid) AND actor_id = CAST(:a AS uuid)
                  AND revoked_at IS NULL AND valid_from <= now()
                  AND (valid_until IS NULL OR valid_until > now())
                ORDER BY valid_from DESC LIMIT 1
            """),
            {"inv": str(investigation_id), "a": str(actor.id)},
        )
    ).scalar_one_or_none()
    if role is None:
        raise forbidden()
    return str(role)


# Tables whose rows belong to exactly one investigation via `investigation_id`.
_CHILD_TABLES = frozenset({
    "annotation", "limitation", "claim", "comparison_assessment", "observation_proposal",
    "processing_experiment", "investigation_question",
})


# Rows scoped through a parent row.
_INDIRECT = {
    "processing_job": """SELECT pe.investigation_id FROM bso.processing_job pj
                         JOIN bso.processing_experiment pe ON pe.id = pj.experiment_id
                         WHERE pj.id = CAST(:id AS uuid)""",
    "disagreement": """SELECT ca.investigation_id FROM bso.disagreement d
                       JOIN bso.comparison_assessment ca ON ca.id = d.comparison_assessment_id
                       WHERE d.id = CAST(:id AS uuid)""",
}


async def require_child(
    db: AsyncSession, actor: Principal, table: str, row_id: UUID | str, need: Need = "read", *, lock: bool = False
) -> UUID:
    """Access to an investigation-scoped row follows its investigation. 404 if the row is missing
    or its investigation is hidden. Returns the investigation id."""
    if table in _CHILD_TABLES:
        sql = f"SELECT investigation_id FROM bso.{table} WHERE id = CAST(:id AS uuid)"
    elif table in _INDIRECT:
        sql = _INDIRECT[table]
    else:
        raise ValueError(f"not an investigation-scoped table: {table}")
    inv = (await db.execute(text(sql), {"id": str(row_id)})).scalar_one_or_none()
    if inv is None:
        raise not_found()
    await require_investigation(db, actor, inv, need, lock=lock)
    return UUID(str(inv))


async def require_steward(db: AsyncSession, actor: Actor) -> None:
    """Re-read the global STEWARD grant inside the request transaction (the authenticate()
    snapshot is from another session), for governance actions."""
    ok = (
        await db.execute(
            text("""SELECT EXISTS (SELECT 1 FROM bso.role_grant g JOIN bso.actor a ON a.id = g.actor_id
                    WHERE g.actor_id = CAST(:a AS uuid) AND g.role = 'STEWARD' AND g.scope_investigation_id IS NULL
                      AND g.revoked_at IS NULL AND a.status = 'ACTIVE')"""),
            {"a": str(actor.id)},
        )
    ).scalar_one()
    if not ok:
        raise forbidden()


REVIEWABLE = ("SUBMITTED", "UNDER_REVIEW", "NEEDS_REVISION")


async def require_review(db: AsyncSession, actor: Actor, contribution_id: UUID | str) -> str:
    """Authorize a review of a contribution; returns the reviewer role label from the assignment.

    Locks the contribution row. 404 unless visible; 403 unless the actor holds an active
    assignment on its investigation, is not its owner (no self-review) and it is reviewable.
    """
    inv = await require_contribution(db, actor, contribution_id, lock=True)
    row = (
        await db.execute(
            text("SELECT owner_actor_id, status FROM bso.contribution WHERE id = CAST(:id AS uuid)"),
            {"id": str(contribution_id)},
        )
    ).one()
    if row.owner_actor_id == actor.id or row.status not in REVIEWABLE:
        raise forbidden()
    return await reviewer_role(db, actor, inv)


def publication_eligible(*_: object) -> bool:
    """Fail-closed contract for M09: nothing is publicly published until governance exists.

    shortcut: always False; M09 replaces it with the publication registry (ARCHITECTURE §6.2).
    """
    return False

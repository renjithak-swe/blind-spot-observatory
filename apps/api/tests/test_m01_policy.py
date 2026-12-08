"""M01-S2 central policy: actor × resource matrix against real rows (test DB).

Actors: two owners, editor, viewer, revoked member, assigned reviewer, expired reviewer,
revoked reviewer, global steward, guest. Resources: an owned investigation, a legacy
(ownerless) investigation, and contributions in every access-relevant state.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from bso import policy
from bso.auth import Actor
from fastapi import HTTPException
from sqlalchemy import text

from tests.auth_helpers import db

pytestmark = pytest.mark.integration


@dataclass
class World:
    actors: dict[str, Actor | None]
    inv: UUID
    legacy_inv: UUID
    contrib: dict[str, UUID]


async def _actor(s, name: str, steward: bool = False) -> Actor:
    aid = (await s.execute(text("INSERT INTO bso.actor (display_name) VALUES (:n) RETURNING id"), {"n": name})).scalar_one()
    if steward:
        await s.execute(text("INSERT INTO bso.role_grant (actor_id, role) VALUES (CAST(:a AS uuid), 'STEWARD')"), {"a": str(aid)})
    return Actor(id=aid, display_name=name, is_global_steward=steward)


async def _contribution(s, inv: UUID, owner: Actor | None, status: str, consent: str | None) -> UUID:
    cid = (await s.execute(text("""
        INSERT INTO bso.contribution (investigation_id, contribution_type, epistemic_class, content, status, owner_actor_id)
        VALUES (CAST(:i AS uuid), 'OBSERVATION', 'SITUATED', '{}', :st, CAST(:o AS uuid)) RETURNING id"""),
        {"i": str(inv), "st": status, "o": str(owner.id) if owner else None})).scalar_one()
    if consent:
        until = {"active": None, "expired": "now() - interval '1 day'"}.get(consent)
        status_ = "WITHDRAWN" if consent == "withdrawn" else "ACTIVE"
        await s.execute(text(f"""
            INSERT INTO bso.consent_record (contribution_id, version_number, status, permitted_purposes,
                permitted_audiences, consent_text_version, valid_until)
            VALUES (CAST(:c AS uuid), 1, :st, ARRAY['research'], ARRAY['investigation'], 'v1', {until or 'NULL'})"""),
            {"c": str(cid), "st": status_})
    return cid


@pytest.fixture
async def world() -> World:
    tag = uuid4().hex[:8]
    async with db() as s:
        a = {n: await _actor(s, f"{n}-{tag}") for n in
             ("owner_a", "owner_b", "editor", "viewer", "revoked_member", "reviewer", "expired_reviewer", "revoked_reviewer")}
        a["steward"] = await _actor(s, f"steward-{tag}", steward=True)
        inv = (await s.execute(text("INSERT INTO bso.investigation (slug, title, owner_actor_id) VALUES (:s, 't', CAST(:o AS uuid)) RETURNING id"),
                               {"s": f"pol-{tag}", "o": str(a["owner_a"].id)})).scalar_one()
        legacy = (await s.execute(text("INSERT INTO bso.investigation (slug, title) VALUES (:s, 'legacy') RETURNING id"),
                                  {"s": f"pol-legacy-{tag}"})).scalar_one()
        for who, role, revoked in (("editor", "EDITOR", False), ("viewer", "VIEWER", False), ("revoked_member", "EDITOR", True)):
            await s.execute(text("""INSERT INTO bso.investigation_membership (investigation_id, actor_id, role, revoked_at)
                                    VALUES (CAST(:i AS uuid), CAST(:a AS uuid), :r, CASE WHEN :rv THEN now() END)"""),
                            {"i": str(inv), "a": str(a[who].id), "r": role, "rv": revoked})
        for who, until, revoked in (("reviewer", None, False), ("expired_reviewer", "past", False), ("revoked_reviewer", None, True)):
            await s.execute(text("""INSERT INTO bso.reviewer_assignment (actor_id, investigation_id, reviewer_role, valid_from, valid_until, revoked_at)
                                    VALUES (CAST(:a AS uuid), CAST(:i AS uuid), 'COMMUNITY_REVIEWER',
                                            now() - interval '2 days',
                                            CASE WHEN :past THEN now() - interval '1 day' END,
                                            CASE WHEN :rv THEN now() END)"""),
                            {"a": str(a[who].id), "i": str(inv), "past": until == "past", "rv": revoked})
        c = {
            "draft": await _contribution(s, inv, a["owner_a"], "DRAFT", "active"),
            "submitted": await _contribution(s, inv, a["owner_a"], "SUBMITTED", "active"),
            "no_consent": await _contribution(s, inv, a["owner_a"], "SUBMITTED", None),
            "expired_consent": await _contribution(s, inv, a["owner_a"], "SUBMITTED", "expired"),
            "withdrawn_consent": await _contribution(s, inv, a["owner_a"], "SUBMITTED", "withdrawn"),
            "withdrawal_requested": await _contribution(s, inv, a["owner_a"], "WITHDRAWAL_REQUESTED", "active"),
            "withdrawn": await _contribution(s, inv, a["owner_a"], "WITHDRAWN", "active"),
            "legacy": await _contribution(s, legacy, None, "SUBMITTED", "active"),
        }
    actors: dict[str, Actor | None] = dict(a)
    actors["guest"] = None
    return World(actors, inv, legacy, c)


async def _outcome(coro) -> int:
    try:
        await coro
    except HTTPException as e:
        return e.status_code
    return 200


# Expected status per actor for investigation read / write / own.
INV = {
    "owner_a": (200, 200, 200), "owner_b": (404, 404, 404), "editor": (200, 200, 403), "viewer": (200, 403, 403),
    "revoked_member": (404, 404, 404), "reviewer": (200, 403, 403), "expired_reviewer": (404, 404, 404),
    "revoked_reviewer": (404, 404, 404), "steward": (200, 403, 403), "guest": (404, 404, 404),
}


@pytest.mark.parametrize("who", list(INV))
async def test_investigation_matrix(world: World, who: str) -> None:
    actor = world.actors[who]
    async with db() as s:
        got = tuple([await _outcome(policy.require_investigation(s, actor, world.inv, need)) for need in ("read", "write", "own")])
    assert got == INV[who]


@pytest.mark.parametrize("who", list(INV))
async def test_legacy_investigation_is_steward_read_only(world: World, who: str) -> None:
    actor = world.actors[who]
    async with db() as s:
        got = tuple([await _outcome(policy.require_investigation(s, actor, world.legacy_inv, need)) for need in ("read", "write", "own")])
    assert got == ((200, 403, 403) if who == "steward" else (404, 404, 404))


# Which actors may read each contribution (everyone else: 404, indistinguishable from missing).
READERS = {
    "draft": {"owner_a"},
    "submitted": {"owner_a", "editor", "viewer", "reviewer", "steward"},
    "no_consent": {"owner_a", "steward"},
    "expired_consent": {"owner_a", "steward"},
    "withdrawn_consent": {"owner_a", "steward"},
    "withdrawal_requested": {"owner_a", "steward"},
    "withdrawn": {"owner_a", "steward"},
    "legacy": {"steward"},
}


@pytest.mark.parametrize("item", list(READERS))
async def test_contribution_read_matrix(world: World, item: str) -> None:
    async with db() as s:
        for who, actor in world.actors.items():
            got = await _outcome(policy.require_contribution(s, actor, world.contrib[item]))
            assert got == (200 if who in READERS[item] else 404), (item, who, got)


async def test_contribution_owner_actions_are_owner_only(world: World) -> None:
    async with db() as s:
        for who, actor in world.actors.items():
            got = await _outcome(policy.require_contribution(s, actor, world.contrib["submitted"], "own"))
            assert got == {"owner_a": 200}.get(who, 403 if who in READERS["submitted"] else 404), (who, got)


async def test_list_predicate_matches_single_lookup(world: World) -> None:
    """Lists and counts use the same predicate as direct lookups: no extra rows, no extra totals."""
    ids = [str(v) for v in world.contrib.values()]
    async with db() as s:
        for who, actor in world.actors.items():
            rows = (await s.execute(text(f"""
                SELECT c.id FROM bso.contribution c
                WHERE c.id = ANY(CAST(:ids AS uuid[])) AND {policy.contribution_visible("c")}"""),
                {"ids": ids, **policy.params(actor)})).scalars().all()
            expected = {world.contrib[k] for k, readers in READERS.items() if who in readers}
            assert set(rows) == expected, who


async def test_reviewer_role_comes_from_active_assignment_only(world: World) -> None:
    async with db() as s:
        assert await policy.reviewer_role(s, world.actors["reviewer"], world.inv) == "COMMUNITY_REVIEWER"
        for who in ("steward", "owner_a", "editor", "expired_reviewer", "revoked_reviewer"):
            assert await _outcome(policy.reviewer_role(s, world.actors[who], world.inv)) == 403, who


async def test_hidden_and_missing_ids_answer_identically(world: World) -> None:
    async with db() as s:
        for probe in (world.inv, uuid4()):
            with pytest.raises(HTTPException) as e:
                await policy.require_investigation(s, world.actors["owner_b"], probe)
            assert (e.value.status_code, e.value.detail) == (404, "Not Found")


def test_publication_is_fail_closed_until_m09() -> None:
    assert policy.publication_eligible(uuid4()) is False

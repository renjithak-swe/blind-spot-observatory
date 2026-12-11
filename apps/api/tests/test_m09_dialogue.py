"""M09-S1: dialogue scoping, server-derived author role, reviewer assignment, review queue, my contributions."""

from __future__ import annotations

import asyncio
import base64
import json
from uuid import uuid4

import pytest
from sqlalchemy import text

from tests.auth_helpers import db, dev_token

pytestmark = pytest.mark.integration


def _sub(token: str) -> str:
    """Actor id for a dev token (the JWT subject is the username; the actor row carries it as display_name)."""
    p = token.split(".")[1]
    name = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))["sub"]
    async def go():
        async with db() as s:
            return str((await s.execute(text("SELECT id FROM bso.actor WHERE display_name = :n ORDER BY created_at DESC LIMIT 1"), {"n": name})).scalar_one())
    return asyncio.run(go())


def _grant_steward(actor_id: str) -> None:
    async def go():
        async with db() as s:
            await s.execute(text("INSERT INTO bso.role_grant (actor_id, role) VALUES (CAST(:a AS uuid), 'STEWARD')"), {"a": actor_id})
    asyncio.run(go())


@pytest.fixture
def world():
    from bso.main import app
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        tag = uuid4().hex[:6]
        tok = {n: dev_token(c, f"{n}-{tag}") for n in ("owner", "rev", "steward", "other")}
        _grant_steward(_sub(tok["steward"]))
        def as_(n):
            c.headers["Authorization"] = f"Bearer {tok[n]}"
            return c
        as_("owner")
        inv = c.post("/api/v1/investigations", json={"slug": f"m09-{tag}", "title": "M09", "questions": ["q?"]}).json()["investigation_id"]
        cid = c.post("/api/v1/contribution-drafts", json={"investigation_id": inv, "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED", "content": {"account": "greener water"}}).json()["contribution_id"]
        c.post(f"/api/v1/contributions/{cid}/consent", json={"permitted_purposes": ["REVIEW"], "permitted_audiences": ["STEWARDS"], "attribution_policy": "ANONYMOUS", "spatial_precision_policy": "NONE"})
        assert c.post(f"/api/v1/contributions/{cid}/submit").status_code == 200
        yield c, as_, inv, cid, tok


def test_assignment_is_steward_only_scoped_and_drives_dialogue_and_queue(world):
    c, as_, inv, cid, tok = world
    rev = _sub(tok["rev"])
    body = {"actor_id": rev, "reviewer_role": "Local ecologist"}
    for n in ("owner", "other", "rev"):
        as_(n)
        assert c.post(f"/api/v1/investigations/{inv}/reviewer-assignments", json=body).status_code in (403, 404), n
    as_("steward")
    assert c.post(f"/api/v1/investigations/{inv}/reviewer-assignments", json={"actor_id": _sub(tok["owner"]), "reviewer_role": "x"}).status_code == 422  # owner cannot review own investigation
    r = c.post(f"/api/v1/investigations/{inv}/reviewer-assignments", json=body)
    assert r.status_code == 201, r.text
    aid = r.json()["assignment_id"]
    assert c.post(f"/api/v1/investigations/{inv}/reviewer-assignments", json=body).status_code == 409

    as_("rev")  # reviewer: sees it in the queue and can talk; role label is derived, a client-sent role is refused
    assert [q["id"] for q in c.get("/api/v1/review/queue").json()] == [cid]
    assert c.post(f"/api/v1/contributions/{cid}/dialogue", json={"body": "Once or several visits?", "author_role": "STEWARD"}).status_code == 422
    assert c.post(f"/api/v1/contributions/{cid}/dialogue", json={"body": "Once or several visits?"}).json()["author_role"] == "REVIEWER"
    as_("owner")
    d = c.get(f"/api/v1/contributions/{cid}/dialogue").json()
    assert d["your_role"] == "CONTRIBUTOR" and [m["author_role"] for m in d["messages"]] == ["REVIEWER"]
    assert c.post(f"/api/v1/contributions/{cid}/dialogue", json={"body": "Several, mornings."}).json()["author_role"] == "CONTRIBUTOR"
    mine = c.get("/api/v1/me/contributions").json()
    assert mine[0]["id"] == cid and mine[0]["review_state"] == "NOT_REVIEWED" and mine[0]["messages"] == 2 and mine[0]["latest_outcome"] is None  # talking is not a verdict
    assert c.get("/api/v1/review/queue").json() == []  # the owner never reviews their own

    as_("other")  # not a participant: cannot read or write (404 hidden, or 403)
    assert c.get(f"/api/v1/contributions/{cid}/dialogue").status_code in (403, 404)
    assert c.post(f"/api/v1/contributions/{cid}/dialogue", json={"body": "hi"}).status_code in (403, 404)

    as_("steward")  # revoke: the reviewer loses access immediately
    assert c.delete(f"/api/v1/reviewer-assignments/{aid}").status_code == 204
    as_("rev")
    assert c.get("/api/v1/review/queue").json() == []
    assert c.get(f"/api/v1/contributions/{cid}/dialogue").status_code in (403, 404)


def test_steward_without_assignment_has_an_empty_queue_and_messages_are_immutable(world):
    c, as_, inv, cid, tok = world
    as_("steward")
    assert c.get("/api/v1/review/queue").json() == []  # stewardship is not review
    assert c.post(f"/api/v1/contributions/{cid}/dialogue", json={"body": "Stewards note"}).json()["author_role"] == "STEWARD"
    async def upd():
        async with db() as s:
            await s.execute(text("UPDATE bso.review_message SET body = 'edited'"))
    with pytest.raises(Exception, match="Updates are not permitted"):
        asyncio.run(upd())


def test_draft_is_not_open_for_dialogue(world):
    c, as_, inv, _, _ = world
    as_("owner")
    d = c.post("/api/v1/contribution-drafts", json={"investigation_id": inv, "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED", "content": {"account": "x"}}).json()["contribution_id"]
    assert c.post(f"/api/v1/contributions/{d}/dialogue", json={"body": "hi"}).status_code == 409


def test_withdrawal_request_denies_reviewers_immediately_but_not_the_steward_or_owner(world):
    c, as_, inv, cid, tok = world
    as_("steward")
    c.post(f"/api/v1/investigations/{inv}/reviewer-assignments", json={"actor_id": _sub(tok["rev"]), "reviewer_role": "Local ecologist"})
    as_("rev")
    assert [q["id"] for q in c.get("/api/v1/review/queue").json()] == [cid]
    as_("owner")
    assert c.post(f"/api/v1/contributions/{cid}/withdrawal", json={"reason_category": "PERSONAL_DATA"}).status_code == 201
    as_("rev")  # logical deny on request, not on the steward's later decision
    assert c.get("/api/v1/review/queue").json() == []
    assert c.get(f"/api/v1/contributions/{cid}/dialogue").status_code in (403, 404)
    as_("owner")
    assert c.get(f"/api/v1/contributions/{cid}/dialogue").status_code == 200
    assert c.post(f"/api/v1/contributions/{cid}/assets", files={"file": ("a.png", b"x", "image/png")}, data={"alt_text": "a"}).status_code == 409
    as_("steward")
    assert c.get(f"/api/v1/contributions/{cid}/dialogue").status_code == 200

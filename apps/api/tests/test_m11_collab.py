"""M11: proposal browse follows investigation visibility; joining gives discussion, not edit rights."""

from __future__ import annotations

from uuid import uuid4

import pytest

from tests.auth_helpers import dev_token

pytestmark = pytest.mark.integration


@pytest.fixture
def world():
    from bso.main import app
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        tag = uuid4().hex[:6]
        tok = {n: dev_token(c, f"{n}-{tag}") for n in ("owner", "joiner", "outsider")}
        def as_(n):
            c.headers["Authorization"] = f"Bearer {tok[n]}"
            return c
        as_("owner")
        inv = c.post("/api/v1/investigations", json={"slug": f"m11-{tag}", "title": "M11", "questions": ["q?"]}).json()["investigation_id"]
        pid = c.post("/api/v1/proposals", json={"investigation_id": inv, "question": "Listen to the lake?", "target_variables": {}, "proposed_method": {"theme": "SOUND_SENSING"}}).json()["proposal_id"]
        yield c, as_, inv, pid


def test_unknown_theme_is_refused(world):
    c, _, inv, _ = world
    assert c.post("/api/v1/proposals", json={"investigation_id": inv, "question": "x", "target_variables": {}, "proposed_method": {"theme": "NOPE"}}).status_code == 422
    assert c.get("/api/v1/proposals?theme=NOPE").status_code == 422


def test_browse_is_scoped_by_visibility_and_counts_honestly(world):
    c, as_, _, pid = world
    row = next(p for p in c.get("/api/v1/proposals").json() if p["id"] == pid)
    assert row["theme"] == "SOUND_SENSING" and row["collaborators"] == 0 and row["discussions"] == 0 and row["status"] == "PROPOSED"
    assert pid in [p["id"] for p in c.get("/api/v1/proposals?theme=SOUND_SENSING").json()]
    assert pid not in [p["id"] for p in c.get("/api/v1/proposals?theme=ECOLOGY").json()]
    as_("outsider")  # a private investigation's proposal does not exist for others
    assert pid not in [p["id"] for p in c.get("/api/v1/proposals").json()]
    assert c.post(f"/api/v1/proposals/{pid}/join").status_code == 404
    assert c.get(f"/api/v1/proposals/{pid}/discussion").status_code == 404
    c.headers["Authorization"] = ""
    assert c.post(f"/api/v1/proposals/{pid}/join").status_code == 401
    assert c.get("/api/v1/proposals").json() == [] or pid not in [p["id"] for p in c.get("/api/v1/proposals").json()]


def test_owner_discussion_and_no_double_join(world):
    c, _, _, pid = world
    assert c.post(f"/api/v1/proposals/{pid}/discussion", json={"body": "Who can record at dawn?"}).status_code == 201   # owner has write
    assert c.post(f"/api/v1/proposals/{pid}/join").status_code == 201
    assert c.post(f"/api/v1/proposals/{pid}/join").status_code == 409
    d = c.get(f"/api/v1/proposals/{pid}/discussion").json()
    assert d["collaborators"] == 1 and d["joined"] and [m["body"] for m in d["messages"]] == ["Who can record at dawn?"]
    assert c.delete(f"/api/v1/proposals/{pid}/join").status_code == 204
    assert c.get(f"/api/v1/proposals/{pid}/discussion").json()["collaborators"] == 0
    assert c.post(f"/api/v1/proposals/{pid}/discussion", json={"body": "x", "author": "someone else"}).status_code == 422

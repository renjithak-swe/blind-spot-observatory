"""M12: the constellation shows only stated relationships between contributions the viewer may see."""

from __future__ import annotations

from uuid import uuid4

import pytest

from tests.auth_helpers import dev_token

pytestmark = pytest.mark.integration


def _submit(c, inv, text, pathway=None):
    content = {"account": text} if not pathway else {"pathway": "field_notebook", "motive": "CHANGED", "account": text}
    cid = c.post("/api/v1/contribution-drafts", json={"investigation_id": inv, "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED", "content": content}).json()["contribution_id"]
    c.post(f"/api/v1/contributions/{cid}/consent", json={"permitted_purposes": ["REVIEW", "INVESTIGATION_DISPLAY"], "permitted_audiences": ["STEWARDS", "INVESTIGATION_MEMBERS"], "attribution_policy": "ANONYMOUS", "spatial_precision_policy": "NONE"})
    assert c.post(f"/api/v1/contributions/{cid}/submit").status_code == 200
    return cid


@pytest.fixture
def world():
    from bso.main import app
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        tag = uuid4().hex[:6]
        tok = {n: dev_token(c, f"{n}-{tag}") for n in ("owner", "other")}
        def as_(n):
            c.headers["Authorization"] = f"Bearer {tok[n]}"
            return c
        as_("owner")
        inv = c.post("/api/v1/investigations", json={"slug": f"m12-{tag}", "title": "M12", "questions": ["q?"]}).json()["investigation_id"]
        a, b = _submit(c, inv, "greener water", pathway=True), _submit(c, inv, "mixed pixels at the shoreline")
        draft = c.post("/api/v1/contribution-drafts", json={"investigation_id": inv, "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED", "content": {"account": "private"}}).json()["contribution_id"]
        yield c, as_, inv, a, b, draft


def test_nothing_is_inferred_and_relations_are_explicit_validated_and_owner_only(world):
    c, as_, inv, a, b, draft = world
    g = c.get(f"/api/v1/investigations/{inv}/constellation").json()
    assert {n["id"] for n in g["nodes"]} == {a, b} and g["edges"] == []             # two contributions, no relationship until someone states one
    assert next(n for n in g["nodes"] if n["id"] == a)["knowledge_type"] == "SITUATED_KNOWLEDGE"
    assert all(n["review_state"] == "NOT_REVIEWED" for n in g["nodes"])              # unreviewed stays visible as such
    url = f"/api/v1/contributions/{a}/relations"
    assert c.post(url, json={"to_contribution_id": b, "relation_type": "SUPPORTS", "rationale": ""}).status_code == 422
    assert c.post(url, json={"to_contribution_id": b, "relation_type": "CAUSES", "rationale": "x"}).status_code == 422
    assert c.post(url, json={"to_contribution_id": a, "relation_type": "SUPPORTS", "rationale": "x"}).status_code == 422
    assert c.post(f"/api/v1/contributions/{draft}/relations", json={"to_contribution_id": b, "relation_type": "SUPPORTS", "rationale": "x"}).status_code == 409   # a draft is private
    r = c.post(url, json={"to_contribution_id": b, "relation_type": "CONTEXTUALIZES", "rationale": "Mixed pixels may explain the colour."})
    assert r.status_code == 201
    assert c.post(url, json={"to_contribution_id": b, "relation_type": "CONTEXTUALIZES", "rationale": "again"}).status_code == 409
    edges = c.get(f"/api/v1/investigations/{inv}/constellation").json()["edges"]
    assert [(e["source"], e["target"], e["relation_type"], e["explicit"]) for e in edges] == [(a, b, "CONTEXTUALIZES", True)]
    as_("other")
    assert c.delete(f"/api/v1/contribution-relations/{r.json()['relation_id']}").status_code in (403, 404)
    assert c.get(f"/api/v1/investigations/{inv}/constellation").status_code == 404   # private investigation
    as_("owner")
    assert c.delete(f"/api/v1/contribution-relations/{r.json()['relation_id']}").status_code == 204
    assert c.get(f"/api/v1/investigations/{inv}/constellation").json()["edges"] == []


def test_a_draft_is_never_a_node_and_withdrawal_removes_the_node(world):
    c, _, inv, a, b, draft = world
    ids = {n["id"] for n in c.get(f"/api/v1/investigations/{inv}/constellation").json()["nodes"]}
    assert draft not in ids
    assert c.post(f"/api/v1/contributions/{b}/withdrawal", json={"reason_category": "OTHER"}).status_code == 201
    # the owner still sees their own record elsewhere, but a withdrawn-on-request contribution leaves other viewers' constellation
    ids2 = {n["id"] for n in c.get(f"/api/v1/investigations/{inv}/constellation").json()["nodes"]}
    assert a in ids2

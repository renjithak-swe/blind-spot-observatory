"""M08-S1: private drafts, revisions, conflict detection, discard, deny-by-default consent, submission eligibility."""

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
        def as_(name: str):
            c.headers["Authorization"] = f"Bearer {dev_token(c, f'{name}-{tag}')}"
            return c
        tag = uuid4().hex[:6]
        as_("owner")
        inv = c.post("/api/v1/investigations", json={"slug": f"m08-{tag}", "title": "M08", "questions": ["q?"]}).json()["investigation_id"]
        yield c, as_, inv


def _draft(c, inv, text="I saw the lake turn green."):
    r = c.post("/api/v1/contribution-drafts", json={"investigation_id": inv, "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED", "content": {"account": text}})
    assert r.status_code == 201, r.text
    return r.json()["contribution_id"]


def test_draft_is_private_has_no_consent_and_cannot_be_submitted_without_choices(world):
    c, as_, inv = world
    cid = _draft(c, inv)
    d = c.get(f"/api/v1/contributions/{cid}/draft").json()
    assert d["consent"] is None and d["revision"] == 1 and d["status"] == "DRAFT" and d["ineligible_reasons"]
    r = c.post(f"/api/v1/contributions/{cid}/submit")
    assert r.status_code == 422 and r.json()["detail"]["error"] == "not_eligible"
    pv = c.get(f"/api/v1/contributions/{cid}/disclosure-preview").json()
    assert pv["only_you_can_see_this_now"] and not any(a["visible"] for a in pv["audiences"])
    as_("someone-else")  # another actor: a draft is invisible (404), not forbidden
    assert c.get(f"/api/v1/contributions/{cid}/draft").status_code == 404
    assert c.put(f"/api/v1/contributions/{cid}/draft", json={"base_revision": 1, "content": {"account": "x"}}).status_code == 404
    assert c.delete(f"/api/v1/contributions/{cid}/draft").status_code == 404


def test_save_makes_revisions_and_stale_save_is_a_conflict_not_an_overwrite(world):
    c, _, inv = world
    cid = _draft(c, inv, "first")
    assert c.put(f"/api/v1/contributions/{cid}/draft", json={"base_revision": 1, "content": {"account": "second"}}).json()["revision"] == 2
    stale = c.put(f"/api/v1/contributions/{cid}/draft", json={"base_revision": 1, "content": {"account": "from an old tab"}})
    assert stale.status_code == 409 and stale.json()["detail"]["error"] == "revision_conflict" and stale.json()["detail"]["current_revision"] == 2
    assert c.get(f"/api/v1/contributions/{cid}/draft").json()["content"] == {"account": "second"}
    assert [r["content"]["account"] for r in c.get(f"/api/v1/contributions/{cid}/revisions").json()] == ["second", "first"]


def _consent(c, cid, **over):
    body = {"permitted_purposes": ["REVIEW"], "permitted_audiences": ["STEWARDS"], "attribution_policy": "ANONYMOUS", "spatial_precision_policy": "NONE", **over}
    r = c.post(f"/api/v1/contributions/{cid}/consent", json=body)
    assert r.status_code == 201, r.text


def test_submission_needs_explicit_valid_choices_and_fixes_a_digest(world):
    c, _, inv = world
    cid = _draft(c, inv)
    _consent(c, cid, permitted_audiences=["PUBLIC"])
    assert any("Public display is not available" in x for x in c.get(f"/api/v1/contributions/{cid}/draft").json()["ineligible_reasons"])
    _consent(c, cid, attribution_policy="PSEUDONYM")  # not in the offered vocabulary
    assert any("credited" in x for x in c.get(f"/api/v1/contributions/{cid}/draft").json()["ineligible_reasons"])
    _consent(c, cid)
    ok = c.post(f"/api/v1/contributions/{cid}/submit")
    assert ok.status_code == 200 and ok.json()["review_state"] == "NOT_REVIEWED" and len(ok.json()["digest"]) == 64
    assert c.put(f"/api/v1/contributions/{cid}/draft", json={"base_revision": 1, "content": {"account": "x"}}).status_code == 409  # no silent edits after submit
    assert c.delete(f"/api/v1/contributions/{cid}/draft").status_code == 409                                                       # submitted: withdrawn, not deleted
    pv = c.get(f"/api/v1/contributions/{cid}/disclosure-preview").json()
    seen = {a["audience"]: a for a in pv["audiences"]}
    assert seen["STEWARDS"]["visible"] and seen["STEWARDS"]["sees"]["credited_as"] == "Anonymous"
    assert not seen["INVESTIGATION_MEMBERS"]["visible"] and not seen["PUBLIC"]["visible"]


def test_discard_removes_the_private_draft_entirely(world):
    c, _, inv = world
    cid = _draft(c, inv)
    _consent(c, cid)
    assert c.delete(f"/api/v1/contributions/{cid}/draft").status_code == 204
    assert c.get(f"/api/v1/contributions/{cid}/draft").status_code == 404
    assert cid not in [d["id"] for d in c.get("/api/v1/me/contribution-drafts").json()]


def test_provisional_consent_defaults_deny_everything():
    from bso.main import app
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        o = c.get("/api/v1/consent/options").json()
    assert o["status"] == "PROVISIONAL" and o["public_publishing_enabled"] is False
    d = o["defaults"]
    assert d["permitted_purposes"] == [] and d["permitted_audiences"] == [] and not (d["redistribution_allowed"] or d["derivative_use_allowed"] or d["ai_processing_allowed"])

"""M10: pathway content is validated server-side; ecological observation states stay distinct."""

from __future__ import annotations

from uuid import uuid4

import pytest
from bso.modules.contributions import pathways
from fastapi import HTTPException

from tests.auth_helpers import dev_token


def _ok(content, t="OBSERVATION", e="SITUATED"):
    pathways.validate(content, t, e)


def _bad(content, t="OBSERVATION", e="SITUATED"):
    with pytest.raises(HTTPException) as x:
        pathways.validate(content, t, e)
    assert x.value.status_code == 422


def test_generic_content_is_untouched_and_unknown_pathway_refused():
    _ok({"account": "anything", "extra": 1})
    _bad({"pathway": "nope"})


def test_field_notebook_vocabularies_lengths_and_class():
    _ok({"pathway": "field_notebook", "motive": "CHANGED", "account": "greener"})
    _bad({"pathway": "field_notebook", "motive": "CHANGED", "account": "x" * 501})
    _bad({"pathway": "field_notebook", "motive": "MADE_UP", "account": "x"})
    _bad({"pathway": "field_notebook", "motive": "CHANGED", "account": "x", "script": "<script>"})   # unknown keys refused
    _bad({"pathway": "field_notebook", "motive": "CHANGED", "account": "x"}, e="EMPIRICAL")           # a notebook entry is situated knowledge


def test_pathway_type_class_combinations():
    _ok({"pathway": "research_studio", "kind": "METHODOLOGICAL_LIMITATION", "title": "t", "account": "s"}, "CHALLENGE", "INFERRED")
    _bad({"pathway": "research_studio", "kind": "METHODOLOGICAL_LIMITATION", "title": "t", "account": "s"}, "NARRATIVE", "INFERRED")
    _ok({"pathway": "beyond_visible", "medium": "SOUND", "account": "s"}, "NARRATIVE", "SPECULATIVE")
    _bad({"pathway": "beyond_visible", "medium": "SOUND", "account": "s"}, "OBSERVATION", "SITUATED")


def test_ecological_states_are_a_closed_set_not_absence():
    base = {"pathway": "living_systems", "survey_area": "south edge", "method": "VISUAL_TRANSECT"}
    for st in ("OBSERVED", "NOT_DETECTED", "NOT_SURVEYED", "UNKNOWN"):
        _ok({**base, "observations": [{"group": "Amphibians", "taxon": "frog", "state": st}]})
    _bad({**base, "observations": [{"group": "Amphibians", "taxon": "frog", "state": "ABSENT"}]})
    _bad({**base, "observations": [{"group": "a", "taxon": "b", "state": "UNKNOWN"}] * 51})
    assert pathways.missing({"pathway": "living_systems"}) == ["Name the survey area."]
    assert pathways.missing({"pathway": "beyond_visible", "account": "s", "rights_confirmed": False}) == ["Confirm you are the creator or have the right to share this work."]


@pytest.mark.integration
def test_draft_api_validates_and_submission_lists_pathway_gaps():
    from bso.main import app
    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        tag = uuid4().hex[:6]
        c.headers["Authorization"] = f"Bearer {dev_token(c, f'p-{tag}')}"
        inv = c.post("/api/v1/investigations", json={"slug": f"m10-{tag}", "title": "M10", "questions": ["q?"]}).json()["investigation_id"]
        body = {"investigation_id": inv, "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED", "content": {"pathway": "field_notebook", "motive": "CHANGED", "account": ""}}
        r = c.post("/api/v1/contribution-drafts", json=body)
        assert r.status_code == 201
        cid = r.json()["contribution_id"]
        d = c.get(f"/api/v1/contributions/{cid}/draft").json()
        assert "Describe what you noticed in your own words." in d["ineligible_reasons"]  # the pathway name alone is not content
        assert c.put(f"/api/v1/contributions/{cid}/draft", json={"base_revision": 1, "content": {"pathway": "field_notebook", "motive": "BAD", "account": "x"}}).status_code == 422
        assert c.put(f"/api/v1/contributions/{cid}/draft", json={"base_revision": 1, "content": {"pathway": "field_notebook", "motive": "CHANGED", "account": "x"}}).status_code == 200
        body["content"]["motive"] = "BAD"
        assert c.post("/api/v1/contribution-drafts", json=body).status_code == 422

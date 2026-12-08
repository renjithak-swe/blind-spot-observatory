"""M01-S3 enforcement: endpoint inventory and adversarial access tests over the real API.

Access classes:
  public       open to anyone, no private data (catalogue discovery, health, dev token)
  visible      readable by whoever the policy lets see the object; guests and others get 404
  write        owner or EDITOR of the investigation (403 if visible, 404 if not)
  owner        owner only (investigation delete; consent, withdrawal request, evidence links
               on one's own contribution)
  reviewer     an active reviewer assignment on the investigation (never the contributor)
  steward      a global STEWARD grant re-checked in the transaction (governance actions)
  authenticated  any ACTIVE actor (creating a new investigation)
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from bso.main import app
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from tests.auth_helpers import db

pytestmark = pytest.mark.integration

INVENTORY: dict[tuple[str, str], str] = {
    ("GET", "/health"): "public",
    ("POST", "/api/v1/auth/token"): "public",
    ("GET", "/api/v1/discovery/providers"): "public",
    ("POST", "/api/v1/discovery/search"): "public",
    ("GET", "/api/v1/investigations"): "visible",
    ("POST", "/api/v1/investigations"): "authenticated",
    ("GET", "/api/v1/investigations/{investigation_id}"): "visible",
    ("DELETE", "/api/v1/investigations/{investigation_id}"): "owner",
    ("PATCH", "/api/v1/investigations/{investigation_id}/status"): "write",
    ("POST", "/api/v1/investigations/{investigation_id}/aoi"): "write",
    ("GET", "/api/v1/investigations/{investigation_id}/annotations"): "visible",
    ("POST", "/api/v1/investigations/{investigation_id}/annotations"): "write",
    ("GET", "/api/v1/investigations/{investigation_id}/claims"): "visible",
    ("POST", "/api/v1/investigations/{investigation_id}/claims"): "write",
    ("GET", "/api/v1/investigations/{investigation_id}/comparison-assessments"): "visible",
    ("GET", "/api/v1/investigations/{investigation_id}/contributions"): "visible",
    ("GET", "/api/v1/investigations/{investigation_id}/evidence"): "visible",
    ("POST", "/api/v1/investigations/{investigation_id}/evidence"): "write",
    ("GET", "/api/v1/investigations/{investigation_id}/limitations"): "visible",
    ("GET", "/api/v1/investigations/{investigation_id}/processing-jobs"): "visible",
    ("GET", "/api/v1/investigations/{investigation_id}/proposals"): "visible",
    ("GET", "/api/v1/investigations/{investigation_id}/questions"): "visible",
    ("GET", "/api/v1/claims/{claim_id}"): "visible",
    ("POST", "/api/v1/claims/{claim_id}/evidence"): "write",
    ("POST", "/api/v1/comparison-assessments"): "write",
    ("GET", "/api/v1/comparison-assessments/{assessment_id}"): "visible",
    ("GET", "/api/v1/comparison-assessments/{assessment_id}/disagreements"): "visible",
    ("POST", "/api/v1/comparison-assessments/{assessment_id}/disagreements"): "write",
    ("GET", "/api/v1/disagreements/{disagreement_id}"): "visible",
    ("POST", "/api/v1/disagreements/{disagreement_id}/claim-links"): "write",
    ("POST", "/api/v1/contributions"): "write",
    ("GET", "/api/v1/contributions/{contribution_id}"): "visible",
    ("POST", "/api/v1/contributions/{contribution_id}/consent"): "owner",
    ("GET", "/api/v1/contributions/{contribution_id}/evidence-links"): "visible",
    ("POST", "/api/v1/contributions/{contribution_id}/evidence-links"): "owner",
    ("GET", "/api/v1/contributions/{contribution_id}/reviews"): "visible",
    ("POST", "/api/v1/contributions/{contribution_id}/reviews"): "reviewer",
    ("PATCH", "/api/v1/contributions/{contribution_id}/status"): "steward",
    ("POST", "/api/v1/contributions/{contribution_id}/withdrawal"): "owner",
    ("GET", "/api/v1/withdrawals/{withdrawal_id}"): "visible",
    ("PATCH", "/api/v1/withdrawals/{withdrawal_id}"): "steward",
    ("GET", "/api/v1/evidence/{evidence_id}"): "visible",
    ("GET", "/api/v1/evidence/{evidence_id}/versions"): "visible",
    ("GET", "/api/v1/evidence-versions/{version_id}"): "visible",
    ("GET", "/api/v1/evidence-versions/{version_id}/limitations"): "visible",
    ("GET", "/api/v1/evidence-versions/{version_id}/sensor-passport"): "visible",
    ("POST", "/api/v1/limitations"): "write",
    ("GET", "/api/v1/limitations/{limitation_id}"): "visible",
    ("GET", "/api/v1/limitations/{limitation_id}/evidence-links"): "visible",
    ("POST", "/api/v1/limitations/{limitation_id}/evidence-links"): "write",
    ("POST", "/api/v1/processing-experiments"): "write",
    ("POST", "/api/v1/processing-experiments/{experiment_id}/jobs"): "write",
    ("GET", "/api/v1/processing-experiments/{experiment_id}/manifest"): "visible",
    ("GET", "/api/v1/processing-jobs/{job_id}"): "visible",
    ("POST", "/api/v1/proposals"): "write",
    ("GET", "/api/v1/proposals/{proposal_id}"): "visible",
    ("PATCH", "/api/v1/proposals/{proposal_id}/status"): "steward",
    ("GET", "/api/v1/provenance/claim/{claim_id}"): "visible",
    ("POST", "/api/v1/provenance/derived-from"): "write",
    ("GET", "/api/v1/provenance/evidence-version/{version_id}"): "visible",
}


def _operations() -> set[tuple[str, str]]:
    return {(m.upper(), p) for p, item in app.openapi()["paths"].items() for m in item if not m.startswith("x-")}


def test_every_route_has_an_access_class() -> None:
    """A new route fails here until someone decides who may call it."""
    ops = _operations()
    assert ops - INVENTORY.keys() == set(), "unclassified routes"
    assert INVENTORY.keys() - ops == set(), "stale inventory entries"


async def test_guest_gets_nothing_private() -> None:
    """Every non-public route: a guest's write is 401; a guest's read of any id is 404."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        for (method, path), cls in INVENTORY.items():
            if cls == "public":
                continue
            url = path
            for seg in ("investigation_id", "claim_id", "assessment_id", "disagreement_id", "contribution_id",
                        "withdrawal_id", "evidence_id", "version_id", "limitation_id", "experiment_id",
                        "job_id", "proposal_id"):
                url = url.replace("{" + seg + "}", str(uuid4()))
            r = await c.request(method, url)
            if method == "GET":
                if path == "/api/v1/investigations":
                    assert r.status_code == 200 and all(i.get("id") for i in r.json()) is not None
                else:
                    assert r.status_code == 404, (method, path, r.status_code)
            else:
                assert r.status_code == 401, (method, path, r.status_code)


# ---------------------------------------------------------------------------
# Two accounts, a member, a guest, a steward: horizontal and vertical escalation.
# ---------------------------------------------------------------------------

class Api:
    def __init__(self, c: AsyncClient, token: str | None) -> None:
        self.c, self.h = c, ({"Authorization": f"Bearer {token}"} if token else {})

    async def get(self, url: str) -> Any:
        return await self.c.get(url, headers=self.h)

    async def post(self, url: str, body: dict) -> Any:
        return await self.c.post(url, json=body, headers=self.h)

    async def patch(self, url: str, body: dict) -> Any:
        return await self.c.patch(url, json=body, headers=self.h)


async def _login(c: AsyncClient, name: str) -> Api:
    r = await c.post("/api/v1/auth/token", data={"username": name})
    assert r.status_code == 200, r.text
    return Api(c, r.json()["access_token"])


CONSENT = {"permitted_purposes": ["research"], "permitted_audiences": ["investigation"], "consent_text_version": "v1"}


@pytest.fixture
async def scene() -> Any:
    tag = uuid4().hex[:8]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        a, b, viewer = await _login(c, f"alice-{tag}"), await _login(c, f"bob-{tag}"), await _login(c, f"vic-{tag}")
        steward = await _login(c, "steward")
        r = await a.post("/api/v1/investigations", {"slug": f"adv-{tag}", "title": "Alice private", "questions": ["q?"]})
        assert r.status_code == 201, r.text
        inv = r.json()["investigation_id"]
        async with db() as s:
            await s.execute(text("""INSERT INTO bso.investigation_membership (investigation_id, actor_id, role)
                SELECT CAST(:i AS uuid), actor_id, 'VIEWER' FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = :v"""),
                            {"i": inv, "v": f"vic-{tag}"})
            ev = (await s.execute(text("""INSERT INTO bso.evidence (title, evidence_kind, epistemic_class)
                VALUES ('adv', 'SOURCE_OBSERVATION', 'EMPIRICAL') RETURNING id"""))).scalar_one()
            acq = (await s.execute(text("INSERT INTO bso.acquisition DEFAULT VALUES RETURNING id"))).scalar_one()
            ver = (await s.execute(text("""INSERT INTO bso.evidence_version (evidence_id, version_number, acquisition_id)
                VALUES (:e, 1, :a) RETURNING id"""), {"e": ev, "a": acq})).scalar_one()
            await s.execute(text("INSERT INTO bso.investigation_evidence (investigation_id, evidence_id) VALUES (CAST(:i AS uuid), :e)"),
                            {"i": inv, "e": ev})
        ids: dict[str, str] = {"inv": inv, "ev": str(ev), "ver": str(ver)}
        r = await a.post("/api/v1/contributions", {"investigation_id": inv, "contribution_type": "OBSERVATION",
                                                   "epistemic_class": "SITUATED", "content": {"text": "mine"}, "consent": CONSENT})
        assert r.status_code == 201, r.text
        ids["contrib"] = r.json()["contribution_id"]
        r = await a.post("/api/v1/contributions", {"investigation_id": inv, "contribution_type": "OBSERVATION",
                                                   "epistemic_class": "SITUATED", "content": {"text": "draft"},
                                                   "consent": CONSENT, "submit": False})
        ids["draft"] = r.json()["contribution_id"]
        r = await a.post(f"/api/v1/investigations/{inv}/claims", {"statement": "NDVI fell", "epistemic_class": "INFERRED"})
        assert r.status_code == 201, r.text
        ids["claim"] = r.json()["claim_id"]
        r = await a.post("/api/v1/limitations", {"investigation_id": inv, "limitation_type": "OCCLUDED",
                                                 "category": "OBSERVATION_AVAILABILITY", "description": "cloud"})
        assert r.status_code == 201, r.text
        ids["lim"] = r.json()["limitation_id"]
        r = await a.post(f"/api/v1/investigations/{inv}/annotations", {"annotation_type": "WHOLE_DATASET",
                                                                       "epistemic_class": "SITUATED", "description": "note"})
        assert r.status_code == 201, r.text
        r = await a.post("/api/v1/proposals", {"investigation_id": inv, "question": "revisit?",
                                               "target_variables": {}, "proposed_method": {}})
        assert r.status_code == 201, r.text
        ids["prop"] = r.json()["proposal_id"]
        r = await a.post(f"/api/v1/contributions/{ids['contrib']}/withdrawal", {"reason_category": "OTHER"})
        ids["withdrawn_contrib"] = ids["contrib"]
        ids["wdr"] = r.json()["withdrawal_id"] if r.status_code == 201 else ""
        yield {"a": a, "b": b, "viewer": viewer, "guest": Api(c, None), "steward": steward, "ids": ids}


def _reads(i: dict[str, str]) -> list[str]:
    return [
        f"/api/v1/investigations/{i['inv']}", f"/api/v1/investigations/{i['inv']}/annotations",
        f"/api/v1/investigations/{i['inv']}/claims", f"/api/v1/investigations/{i['inv']}/contributions",
        f"/api/v1/investigations/{i['inv']}/limitations", f"/api/v1/investigations/{i['inv']}/proposals",
        f"/api/v1/investigations/{i['inv']}/questions", f"/api/v1/investigations/{i['inv']}/evidence",
        f"/api/v1/investigations/{i['inv']}/processing-jobs", f"/api/v1/investigations/{i['inv']}/comparison-assessments",
        f"/api/v1/claims/{i['claim']}", f"/api/v1/limitations/{i['lim']}", f"/api/v1/proposals/{i['prop']}",
        f"/api/v1/provenance/claim/{i['claim']}", f"/api/v1/evidence/{i['ev']}", f"/api/v1/evidence/{i['ev']}/versions",
        f"/api/v1/evidence-versions/{i['ver']}", f"/api/v1/evidence-versions/{i['ver']}/limitations",
        f"/api/v1/provenance/evidence-version/{i['ver']}",
    ]


@pytest.mark.parametrize("who", ["b", "guest"])
async def test_outsiders_cannot_read_by_direct_id(scene: Any, who: str) -> None:
    """Horizontal: another account and a guest get 404 everywhere, exactly like a missing id."""
    for url in _reads(scene["ids"]):
        r = await scene[who].get(url)
        assert r.status_code == 404, (who, url, r.status_code)
        assert r.json() == {"detail": "Not Found"}, url


@pytest.mark.parametrize("who", ["b", "guest"])
async def test_outsiders_see_nothing_in_lists(scene: Any, who: str) -> None:
    r = await scene[who].get("/api/v1/investigations")
    assert r.status_code == 200
    assert scene["ids"]["inv"] not in {x["id"] for x in r.json()}


async def test_owner_and_viewer_can_read(scene: Any) -> None:
    for who in ("a", "viewer"):
        for url in _reads(scene["ids"]):
            r = await scene[who].get(url)
            assert r.status_code == 200, (who, url, r.status_code, r.text[:200])


async def test_draft_and_withdrawal_requested_are_hidden_from_members(scene: Any) -> None:
    i = scene["ids"]
    for cid in (i["draft"], i["withdrawn_contrib"]):
        assert (await scene["a"].get(f"/api/v1/contributions/{cid}")).status_code == 200
        assert (await scene["viewer"].get(f"/api/v1/contributions/{cid}")).status_code == 404
    listed = {x["id"] for x in (await scene["viewer"].get(f"/api/v1/investigations/{i['inv']}/contributions")).json()}
    assert i["draft"] not in listed and i["withdrawn_contrib"] not in listed
    # The steward sees the withdrawal-requested contribution and its request, never the draft.
    assert (await scene["steward"].get(f"/api/v1/contributions/{i['withdrawn_contrib']}")).status_code == 200
    assert (await scene["steward"].get(f"/api/v1/contributions/{i['draft']}")).status_code == 404
    if i["wdr"]:
        assert (await scene["viewer"].get(f"/api/v1/withdrawals/{i['wdr']}")).status_code == 404
        assert (await scene["steward"].get(f"/api/v1/withdrawals/{i['wdr']}")).status_code == 200


async def test_writes_by_outsiders_are_404_and_by_viewers_403(scene: Any) -> None:
    """Horizontal (other account → 404, existence not revealed) and vertical (viewer → 403)."""
    i = scene["ids"]
    writes = [
        ("post", f"/api/v1/investigations/{i['inv']}/claims", {"statement": "x", "epistemic_class": "INFERRED"}),
        ("post", f"/api/v1/investigations/{i['inv']}/annotations", {"annotation_type": "WHOLE_DATASET", "epistemic_class": "SITUATED", "description": "x"}),
        ("post", "/api/v1/limitations", {"investigation_id": i["inv"], "limitation_type": "OCCLUDED", "category": "OBSERVATION_AVAILABILITY", "description": "x"}),
        ("post", "/api/v1/proposals", {"investigation_id": i["inv"], "question": "x", "target_variables": {}, "proposed_method": {}}),
        ("post", f"/api/v1/claims/{i['claim']}/evidence", {"evidence_version_id": i["ver"], "relationship_type": "SUPPORTS"}),
        ("post", f"/api/v1/limitations/{i['lim']}/evidence-links", {"evidence_version_id": i["ver"]}),
        ("post", "/api/v1/contributions", {"investigation_id": i["inv"], "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED", "content": {}, "consent": CONSENT}),
    ]
    for who, expected in (("b", 404), ("viewer", 403)):
        for method, url, body in writes:
            r = await getattr(scene[who], method)(url, body)
            assert r.status_code == expected, (who, url, r.status_code, r.text[:200])


async def test_steward_cannot_edit_content_or_delete(scene: Any) -> None:
    """Vertical: governance authority is not content authority."""
    i = scene["ids"]
    r = await scene["steward"].post(f"/api/v1/investigations/{i['inv']}/claims", {"statement": "x", "epistemic_class": "INFERRED"})
    assert r.status_code == 403
    r = await scene["steward"].c.delete(f"/api/v1/investigations/{i['inv']}", headers=scene["steward"].h)
    assert r.status_code == 403
    r = await scene["b"].c.delete(f"/api/v1/investigations/{i['inv']}", headers=scene["b"].h)
    assert r.status_code == 404


async def test_contribution_owner_actions_are_owner_only(scene: Any) -> None:
    i = scene["ids"]
    r = await scene["a"].post("/api/v1/contributions", {"investigation_id": i["inv"], "contribution_type": "OBSERVATION",
                                                        "epistemic_class": "SITUATED", "content": {}, "consent": CONSENT})
    cid = r.json()["contribution_id"]
    for who, expected in (("viewer", 403), ("b", 404), ("steward", 403)):
        assert (await scene[who].post(f"/api/v1/contributions/{cid}/consent", CONSENT)).status_code == expected, who
        assert (await scene[who].post(f"/api/v1/contributions/{cid}/withdrawal", {"reason_category": "OTHER"})).status_code == expected, who
        assert (await scene[who].post(f"/api/v1/contributions/{cid}/evidence-links",
                                      {"evidence_version_id": i["ver"], "relationship_type": "DESCRIBES"})).status_code == expected, who


async def test_governance_routes_refuse_non_stewards(scene: Any) -> None:
    i = scene["ids"]
    for who in ("a", "viewer", "b"):
        r = await scene[who].patch(f"/api/v1/proposals/{i['prop']}/status", {"status": "ACCEPTED"})
        assert r.status_code == 403, who
        if i["wdr"]:
            r = await scene[who].patch(f"/api/v1/withdrawals/{i['wdr']}", {"stewardship_decision": "APPROVED", "containment_status": "PENDING"})
            assert r.status_code == 403, who


async def test_links_cannot_cross_investigations(scene: Any) -> None:
    """Bob's own investigation cannot pull Alice's evidence into its claims or limitations."""
    b, i = scene["b"], scene["ids"]
    r = await b.post("/api/v1/investigations", {"slug": f"bob-{uuid4().hex[:8]}", "title": "Bob"})
    binv = r.json()["investigation_id"]
    claim = (await b.post(f"/api/v1/investigations/{binv}/claims", {"statement": "x", "epistemic_class": "INFERRED"})).json()["claim_id"]
    r = await b.post(f"/api/v1/claims/{claim}/evidence", {"evidence_version_id": i["ver"], "relationship_type": "SUPPORTS"})
    assert r.status_code == 422
    r = await b.post("/api/v1/proposals", {"investigation_id": binv, "question": "x", "target_variables": {},
                                           "proposed_method": {}, "originating_limitation_id": i["lim"]})
    assert r.status_code == 404  # Alice's limitation is not even visible to Bob

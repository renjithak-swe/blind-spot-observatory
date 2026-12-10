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

SMALL_AOI = {"type": "Polygon", "coordinates": [[[77.601, 12.901], [77.609, 12.901], [77.609, 12.909],
                                                 [77.601, 12.909], [77.601, 12.901]]]}  # ~0.8 km², M03-S1 analysis area

INVENTORY: dict[tuple[str, str], str] = {
    ("GET", "/health"): "public",
    ("POST", "/api/v1/auth/token"): "public",
    # M01-S4 BFF: sign-in endpoints are public by nature; session/logout act on the caller's own cookie.
    ("GET", "/api/v1/auth/login"): "public",
    ("GET", "/api/v1/auth/callback"): "public",
    ("GET", "/api/v1/auth/session"): "public",
    ("POST", "/api/v1/auth/logout"): "public",
    ("POST", "/api/v1/auth/dev-session"): "public",
    ("GET", "/api/v1/discovery/providers"): "public",
    ("GET", "/api/v1/ways-of-knowing"): "public",  # registry projection only (M07/G18)
    ("POST", "/api/v1/discovery/search"): "public",
    ("POST", "/api/v1/discovery/passport"): "public",  # D-VS-1 slice C: live read, nothing stored
    ("POST", "/api/v1/places/search"): "public",
    ("POST", "/api/v1/coverage"): "public",  # stateless: reads public scene masks, nothing stored
    ("POST", "/api/v1/scene-views"): "public",  # stateless: renders a public scene, nothing stored
    ("POST", "/api/v1/terrain/summary"): "public",  # stateless: fixed public DEM, nothing stored
    ("POST", "/api/v1/aoi/validate"): "public",  # M03-S1: stateless check, nothing stored
    # M03-S2 handoff: a guest's own draft, reached only through this browser's HttpOnly cookie.
    ("POST", "/api/v1/handoff"): "public",
    ("GET", "/api/v1/handoff"): "public",
    ("DELETE", "/api/v1/handoff"): "public",
    ("POST", "/api/v1/handoff/claim"): "authenticated",  # M03-S1 broker; peer rate limit + global pacing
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
    # M06-S2: a read of the investigation, but signed in only: it calls an upstream provider.
    ("POST", "/api/v1/investigations/{investigation_id}/temporal-availability"): "visible",
    ("GET", "/api/v1/investigations/{investigation_id}/proposals"): "visible",
    ("GET", "/api/v1/investigations/{investigation_id}/questions"): "visible",
    ("POST", "/api/v1/investigations/{investigation_id}/questions"): "write",
    ("GET", "/api/v1/investigations/{investigation_id}/ways-of-knowing"): "visible",
    ("GET", "/api/v1/claims/{claim_id}"): "visible",
    ("POST", "/api/v1/claims/{claim_id}/evidence"): "write",
    ("POST", "/api/v1/comparison-assessments"): "write",
    ("GET", "/api/v1/comparison-assessments/{assessment_id}"): "visible",
    ("GET", "/api/v1/comparison-assessments/{assessment_id}/disagreements"): "visible",
    ("POST", "/api/v1/comparison-assessments/{assessment_id}/disagreements"): "write",
    ("GET", "/api/v1/disagreements/{disagreement_id}"): "visible",
    ("POST", "/api/v1/disagreements/{disagreement_id}/claim-links"): "write",
    ("POST", "/api/v1/contributions"): "write",
    # M08-S1 private drafts: owner-only, deny by default
    ("GET", "/api/v1/consent/options"): "public",
    ("POST", "/api/v1/contribution-drafts"): "write",
    ("GET", "/api/v1/me/contribution-drafts"): "authenticated",
    ("GET", "/api/v1/me/contributions"): "owner",  # the caller's own list; covered by test_m09_dialogue.py
    ("GET", "/api/v1/review/queue"): "owner",
    ("GET", "/api/v1/contributions/{contribution_id}/dialogue"): "owner",  # participants only
    ("POST", "/api/v1/contributions/{contribution_id}/dialogue"): "owner",
    ("POST", "/api/v1/investigations/{investigation_id}/reviewer-assignments"): "steward",
    ("DELETE", "/api/v1/reviewer-assignments/{assignment_id}"): "steward",
    ("GET", "/api/v1/contributions/{contribution_id}/draft"): "owner",
    ("PUT", "/api/v1/contributions/{contribution_id}/draft"): "owner",
    ("DELETE", "/api/v1/contributions/{contribution_id}/draft"): "owner",
    ("GET", "/api/v1/contributions/{contribution_id}/revisions"): "owner",
    ("GET", "/api/v1/contributions/{contribution_id}/disclosure-preview"): "owner",
    ("POST", "/api/v1/contributions/{contribution_id}/submit"): "owner",
    ("GET", "/api/v1/proposals"): "public",
    ("POST", "/api/v1/proposals/{proposal_id}/join"): "visible",
    ("DELETE", "/api/v1/proposals/{proposal_id}/join"): "visible",
    ("GET", "/api/v1/proposals/{proposal_id}/discussion"): "visible",
    ("POST", "/api/v1/proposals/{proposal_id}/discussion"): "visible",
    ("GET", "/api/v1/investigations/{investigation_id}/constellation"): "visible",
    ("POST", "/api/v1/contributions/{contribution_id}/relations"): "owner",
    ("DELETE", "/api/v1/contribution-relations/{relation_id}"): "owner",
    ("POST", "/api/v1/contributions/{contribution_id}/assets"): "owner",
    ("GET", "/api/v1/contributions/{contribution_id}/assets"): "owner",
    ("GET", "/api/v1/contribution-assets/{asset_id}/content"): "owner",
    ("DELETE", "/api/v1/contribution-assets/{asset_id}"): "owner",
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
    ("GET", "/api/v1/evidence-versions/{version_id}/compatibility/{other_version_id}"): "visible",
    ("POST", "/api/v1/processing-experiments/{experiment_id}/replay"): "write",
    ("GET", "/api/v1/processing-experiments/{experiment_id}/tiles/{z}/{x}/{y}.png"): "visible",
    ("GET", "/api/v1/processing-experiments/{experiment_id}/point/{lon}/{lat}"): "visible",
    ("GET", "/api/v1/processing-jobs/{job_id}"): "visible",
    ("POST", "/api/v1/processing-jobs/{job_id}/cancel"): "write",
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
            await s.execute(text("INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id) VALUES (CAST(:i AS uuid), :v)"),
                            {"i": inv, "v": ver})
            ev2 = (await s.execute(text("""INSERT INTO bso.evidence (title, evidence_kind, epistemic_class)
                VALUES ('adv2', 'SOURCE_OBSERVATION', 'EMPIRICAL') RETURNING id"""))).scalar_one()
            ver2 = (await s.execute(text("""INSERT INTO bso.evidence_version (evidence_id, version_number)
                VALUES (:e, 1) RETURNING id"""), {"e": ev2})).scalar_one()
            await s.execute(text("INSERT INTO bso.investigation_evidence (investigation_id, evidence_id) VALUES (CAST(:i AS uuid), :e)"),
                            {"i": inv, "e": ev2})
            await s.execute(text("INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id) VALUES (CAST(:i AS uuid), :v)"),
                            {"i": inv, "v": ver2})
        ids: dict[str, str] = {"inv": inv, "ev": str(ev), "ver": str(ver), "asset": str(uuid4())}  # asset routes: 401 inventory only; behaviour in test_m08_media.py
        r = await a.post("/api/v1/comparison-assessments", {
            "investigation_id": inv, "purpose": "x", "suitability": "CONDITIONAL", "temporal_assessment": {},
            "spatial_assessment": {}, "spectral_assessment": {}, "processing_assessment": {}, "quality_assessment": {},
            "rationale": "x", "inputs": [{"evidence_version_id": str(ver)}, {"evidence_version_id": str(ver2)}]})
        assert r.status_code == 201, r.text
        ids["ca"] = r.json()["assessment_id"]
        r = await a.post(f"/api/v1/comparison-assessments/{ids['ca']}/disagreements", {"disagreement_type": "SENSOR_DISAGREEMENT"})
        assert r.status_code == 201, r.text
        ids["dis"] = r.json()["disagreement_id"]
        r = await a.post(f"/api/v1/investigations/{inv}/aoi", {"name": "analysis", "geojson": SMALL_AOI})
        assert r.status_code == 201, r.text
        r = await a.post("/api/v1/processing-experiments", {
            "investigation_id": inv, "name": "ndvi", "operation_name": "sentinel2_ndvi", "operation_version": "1.0.0",
            "aoi_version_id": r.json()["aoi_id"], "inputs": [{"evidence_version_id": str(ver), "input_role": "source"}]})
        assert r.status_code == 201, r.text
        ids["exp"] = r.json()["experiment_id"]
        r = await a.c.post(f"/api/v1/processing-experiments/{ids['exp']}/jobs", headers={**a.h, "Idempotency-Key": uuid4().hex})
        assert r.status_code in (201, 202), r.text
        ids["job"] = r.json()["job_id"]
        r = await a.post("/api/v1/contributions", {"investigation_id": inv, "contribution_type": "OBSERVATION",
                                                   "epistemic_class": "SITUATED", "content": {"text": "visible"}, "consent": CONSENT})
        assert r.status_code == 201, r.text
        ids["visible_contrib"] = r.json()["contribution_id"]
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
        assert r.status_code == 201, r.text
        ids["wdr"] = r.json()["withdrawal_id"]
        yield {"a": a, "b": b, "viewer": viewer, "guest": Api(c, None), "steward": steward, "ids": ids}


_PARAM_IDS = {"investigation_id": "inv", "claim_id": "claim", "assessment_id": "ca", "disagreement_id": "dis",
              "contribution_id": "visible_contrib", "withdrawal_id": "wdr", "evidence_id": "ev", "version_id": "ver",
              "other_version_id": "ver",
              "limitation_id": "lim", "asset_id": "asset", "assignment_id": "asset", "relation_id": "asset", "experiment_id": "exp", "job_id": "job", "proposal_id": "prop"}


def _url(path: str, ids: dict[str, str]) -> str:
    for param, key in _PARAM_IDS.items():
        path = path.replace("{" + param + "}", ids[key])
    path = path.replace("{z}/{x}/{y}", "0/0/0").replace("{lon}/{lat}", "77.6/12.9")
    assert "{" not in path, path
    return path


def _private(method: str) -> list[tuple[str, str]]:
    # "owner" GETs (M08 drafts) are owner-only reads, covered by tests/test_m08_drafts.py; these generic tests assume reader-visible GETs.
    return [(m, p) for (m, p), cls in INVENTORY.items() if m == method and cls != "public" and not (method == "GET" and cls == "owner")]


@pytest.mark.parametrize("who", ["b", "guest"])
async def test_outsiders_cannot_read_by_direct_id(scene: Any, who: str) -> None:
    """Horizontal: every private GET, with ids that really exist, is the same 404 as a missing id."""
    for _, path in _private("GET"):
        if path in ("/api/v1/investigations", "/api/v1/me/contribution-drafts"):  # lists of the caller's own items
            continue
        r = await scene[who].get(_url(path, scene["ids"]))
        assert r.status_code == 404, (who, path, r.status_code)
        assert r.json() == {"detail": "Not Found"}, path


async def test_guest_writes_are_401(scene: Any) -> None:
    for method, path in [op for op, cls in INVENTORY.items() if op[0] != "GET" and cls != "public"]:
        r = await scene["guest"].c.request(method, _url(path, scene["ids"]), json={})
        assert r.status_code == 401, (method, path, r.status_code)


@pytest.mark.parametrize("who", ["b", "guest"])
async def test_outsiders_see_nothing_in_lists(scene: Any, who: str) -> None:
    r = await scene[who].get("/api/v1/investigations")
    assert r.status_code == 200
    assert scene["ids"]["inv"] not in {x["id"] for x in r.json()}


async def test_owner_and_viewer_can_read(scene: Any) -> None:
    for who in ("a", "viewer"):
        for _, path in _private("GET"):
            r = await scene[who].get(_url(path, scene["ids"]))
            expected = 404 if (who == "viewer" and path == "/api/v1/withdrawals/{withdrawal_id}") else 200
            if path.endswith("/sensor-passport"):
                expected = 422  # authorized; the raw-SQL version has no catalogue snapshot
            if path.endswith(("/manifest", ".png", "/{lat}")):  # authorized; the job never ran. Not the hidden-object 404:
                assert r.status_code == 404 and r.json()["detail"] != "Not Found", (who, r.text)
                continue
            assert r.status_code == expected, (who, path, r.status_code, r.text[:200])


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


async def test_shared_evidence_versions_are_scoped_per_investigation(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two investigations register the same public catalogue item through the real endpoint.
    Each gets its own version; neither sees, reuses or links the other's version or notes."""
    import json
    from pathlib import Path

    from bso.modules.catalogue.stac_adapter import _normalize_item
    from bso.modules.evidence import router as evidence_router

    item = json.loads((Path(__file__).parent / "fixtures" / "stac" / "earth_search_item.json").read_text())
    item["id"] = f"shared-{uuid4().hex}"  # a fresh catalogue item for this test
    candidate = _normalize_item(item, "earth_search", "sentinel2_l2a_collection1", "sentinel-2-c1-l2a")

    async def fake_inspect(self: Any, collection: str, item_id: str) -> Any:
        return candidate
    monkeypatch.setattr(evidence_router.StacCatalogueProvider, "inspect", fake_inspect)

    async def fake_licence(self: Any, collection: str) -> dict[str, Any]:
        return {"status": "REPORTED", "identifier": "proprietary", "url": "https://example.invalid/legal",
                "collection": "sentinel-2-c1-l2a", "retrieved_at": "2026-12-09T00:00:00+00:00"}
    monkeypatch.setattr(evidence_router.StacCatalogueProvider, "collection_licence", fake_licence)

    tag = uuid4().hex[:8]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        a, b = await _login(c, f"alice-{tag}"), await _login(c, f"bob-{tag}")
        reg = {"provider": "earth_search", "collection": "sentinel2_l2a_collection1", "provider_item_id": item["id"]}
        ainv = (await a.post("/api/v1/investigations", {"slug": f"sa-{tag}", "title": "A"})).json()["investigation_id"]
        binv = (await b.post("/api/v1/investigations", {"slug": f"sb-{tag}", "title": "B"})).json()["investigation_id"]
        ra = await a.post(f"/api/v1/investigations/{ainv}/evidence", {**reg, "notes": "alice private note"})
        rb = await b.post(f"/api/v1/investigations/{binv}/evidence", {**reg, "notes": "bob note"})
        assert ra.status_code == 201 and rb.status_code == 201, (ra.text, rb.text)
        av, bv = ra.json()["evidence_version_id"], rb.json()["evidence_version_id"]
        ev = ra.json()["evidence_id"]
        assert rb.json()["evidence_id"] == ev and av != bv  # shared identity, separate versions

        # Bob cannot read Alice's version, her notes or her passport; his lists show only his own version.
        for url in (f"/api/v1/evidence-versions/{av}", f"/api/v1/evidence-versions/{av}/sensor-passport",
                    f"/api/v1/evidence-versions/{av}/limitations", f"/api/v1/provenance/evidence-version/{av}"):
            r = await b.get(url)
            assert r.status_code == 404 and r.json() == {"detail": "Not Found"}, url
        assert [v["id"] for v in (await b.get(f"/api/v1/evidence/{ev}/versions")).json()] == [bv]
        detail = (await b.get(f"/api/v1/evidence/{ev}")).text
        assert av not in detail and "alice private note" not in detail
        counts = (await b.get(f"/api/v1/investigations/{binv}/evidence")).json()
        assert [x["version_count"] for x in counts] == [1]

        # Re-registering returns Bob's own version, never Alice's (or the latest overall).
        again = await b.post(f"/api/v1/investigations/{binv}/evidence", reg)
        assert again.json()["evidence_version_id"] == bv and again.json()["was_new_version"] is False

        # Bob cannot pull Alice's version into his own work.
        claim = (await b.post(f"/api/v1/investigations/{binv}/claims", {"statement": "x", "epistemic_class": "INFERRED"})).json()["claim_id"]
        assert (await b.post(f"/api/v1/claims/{claim}/evidence", {"evidence_version_id": av, "relationship_type": "SUPPORTS"})).status_code == 422
        baoi = (await b.post(f"/api/v1/investigations/{binv}/aoi", {"name": "b", "geojson": SMALL_AOI})).json()["aoi_id"]
        r = await b.post("/api/v1/processing-experiments", {"investigation_id": binv, "name": "x", "operation_name": "sentinel2_ndvi",
                                                            "operation_version": "1.0.0", "aoi_version_id": baoi,
                                                            "inputs": [{"evidence_version_id": av, "input_role": "source"}]})
        assert r.status_code == 422 and "analysis area" not in r.text, r.text  # refused for the foreign version
        r = await b.post("/api/v1/provenance/derived-from", {"derived_evidence_version_id": bv, "source_evidence_version_id": av,
                                                             "derivation_method": "x"})
        assert r.status_code == 404


@pytest.mark.asyncio
async def test_editor_cannot_archive_or_restore_an_investigation(scene: Any) -> None:
    """Archiving is owner-only (as DELETE is): an EDITOR could otherwise hide or revive the owner's investigation."""
    inv = scene["ids"]["inv"]
    async with db() as s:
        await s.execute(text("UPDATE bso.investigation_membership SET role = 'EDITOR' WHERE investigation_id = CAST(:i AS uuid)"), {"i": inv})
    editor, owner = scene["viewer"], scene["a"]
    url = f"/api/v1/investigations/{inv}/status"
    assert (await editor.c.patch(url, params={"status": "UNDER_REVIEW"}, headers=editor.h)).status_code == 200  # ordinary edits stay allowed
    assert (await editor.c.patch(url, params={"status": "ARCHIVED"}, headers=editor.h)).status_code == 403
    assert (await owner.c.patch(url, params={"status": "ARCHIVED"}, headers=owner.h)).status_code == 200
    assert (await editor.c.patch(url, params={"status": "ACTIVE"}, headers=editor.h)).status_code in (403, 404)  # cannot revive it
    assert (await owner.c.patch(url, params={"status": "ACTIVE"}, headers=owner.h)).status_code == 200


@pytest.mark.asyncio
async def test_stewards_only_consent_hides_a_contribution_from_members(scene: Any) -> None:
    """A contribution consented for STEWARDS only is not shown to ordinary investigation members."""
    cid = scene["ids"]["visible_contrib"]
    viewer, owner = scene["viewer"], scene["a"]
    assert (await viewer.get(f"/api/v1/contributions/{cid}")).status_code == 200
    r = await owner.post(f"/api/v1/contributions/{cid}/consent", {"permitted_purposes": ["REVIEW"], "permitted_audiences": ["STEWARDS"],
                                                                  "attribution_policy": "ANONYMOUS", "spatial_precision_policy": "NONE", "consent_text_version": "v2"})
    assert r.status_code in (200, 201), r.text
    assert (await viewer.get(f"/api/v1/contributions/{cid}")).status_code == 404
    assert (await owner.get(f"/api/v1/contributions/{cid}")).status_code == 200
    assert (await scene["steward"].get(f"/api/v1/contributions/{cid}")).status_code == 200


@pytest.mark.asyncio
async def test_consent_cannot_change_once_review_has_started(scene: Any) -> None:
    """What a reviewer assessed does not change silently: no new consent version after review starts."""
    cid, owner = scene["ids"]["contrib"], scene["a"]
    async with db() as s:
        await s.execute(text("UPDATE bso.contribution SET status = 'UNDER_REVIEW' WHERE id = CAST(:c AS uuid)"), {"c": cid})
    r = await owner.post(f"/api/v1/contributions/{cid}/consent", {"permitted_purposes": ["research"], "permitted_audiences": ["PUBLIC"],
                                                                  "consent_text_version": "v2", "valid_from": "not a date"})
    assert r.status_code == 409, r.text


@pytest.mark.asyncio
async def test_input_bounds_on_investigations_annotations_and_registration(scene: Any) -> None:
    """Oversized or malformed input is refused with a 422, never stored or turned into a 500."""
    a, inv = scene["a"], scene["ids"]["inv"]
    assert (await a.post("/api/v1/investigations", {"slug": "x" * 101, "title": "t", "questions": []})).status_code == 422
    assert (await a.post("/api/v1/investigations", {"slug": "bad slug!", "title": "t", "questions": []})).status_code == 422
    assert (await a.post("/api/v1/investigations", {"slug": "ok-slug", "title": "t" * 301, "questions": []})).status_code == 422
    r = await a.post(f"/api/v1/investigations/{inv}/annotations", {"annotation_type": "TEMPORAL", "epistemic_class": "SITUATED",
                                                                  "description": "d", "temporal_start": "not a date"})
    assert r.status_code == 422, r.text
    r = await a.post(f"/api/v1/investigations/{inv}/annotations", {"annotation_type": "SPATIAL", "epistemic_class": "SITUATED", "description": "d",
                                                                  "geometry_geojson": {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]}})
    assert r.status_code == 422, r.text  # a self-crossing outline
    r = await a.post(f"/api/v1/investigations/{inv}/evidence", {"provider": "p", "collection": "c", "provider_item_id": "i" * 301})
    assert r.status_code == 422, r.text


@pytest.mark.asyncio
async def test_ndvi_refuses_a_landsat_scene_with_the_reason(scene: Any) -> None:
    """Landsat is searchable and registrable, but its pixels (requester-pays) are not processed: refuse, never run with Sentinel-2 bands."""
    a, inv = scene["a"], scene["ids"]["inv"]
    async with db() as s:
        src = (await s.execute(text("""INSERT INTO bso.external_source (provider_name, catalogue_name, catalogue_endpoint, collection_id, access_mode)
            VALUES ('earth_search', 'earth_search', :u, 'landsat-c2-l2', 'PUBLIC') RETURNING id"""), {"u": f"https://{uuid4().hex}.example/v1"})).scalar_one()
        ev = (await s.execute(text("""INSERT INTO bso.evidence (title, evidence_kind, epistemic_class, source_external_source_id)
            VALUES ('landsat', 'SOURCE_OBSERVATION', 'EMPIRICAL', :s) RETURNING id"""), {"s": src})).scalar_one()
        ver = (await s.execute(text("INSERT INTO bso.evidence_version (evidence_id, version_number) VALUES (:e, 1) RETURNING id"), {"e": ev})).scalar_one()
        await s.execute(text("INSERT INTO bso.investigation_evidence (investigation_id, evidence_id) VALUES (CAST(:i AS uuid), :e)"), {"i": inv, "e": ev})
        await s.execute(text("INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id) VALUES (CAST(:i AS uuid), :v)"), {"i": inv, "v": ver})
    aoi = await a.post(f"/api/v1/investigations/{inv}/aoi", {"name": "analysis2", "geojson": SMALL_AOI})
    r = await a.post("/api/v1/processing-experiments", {
        "investigation_id": inv, "name": "ndvi", "operation_name": "sentinel2_ndvi", "operation_version": "2.0.0",
        "aoi_version_id": aoi.json()["aoi_id"], "inputs": [{"evidence_version_id": str(ver), "input_role": "source"}]})
    assert r.status_code == 422, r.text
    assert r.json()["detail"]["code"] == "sensor_not_supported"
    body = {"investigation_id": inv, "name": "n", "operation_version": "1.0.0", "aoi_version_id": aoi.json()["aoi_id"],
            "inputs": [{"evidence_version_id": str(ver), "input_role": "source"}]}
    r = await a.post("/api/v1/processing-experiments", {**body, "operation_name": "landsat_ndvi"})
    assert r.status_code == 201, r.text
    r = await a.post("/api/v1/processing-experiments", {**body, "operation_name": "missingness"})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "sensor_not_supported", r.text

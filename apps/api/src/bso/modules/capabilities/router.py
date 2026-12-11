"""M07: question requirements (Question Lab) and deterministic ways-of-knowing recommendations.

No AI. Six distinct groups, each saying what it is: what exists here, what is only potentially
relevant, what is not connected, what needs fieldwork, who could be invited, what is unresolved.
Nothing is invented: a method is never reported as available data.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text

from bso import policy
from bso.auth import ActorDep, OptionalActorDep
from bso.db.session import DbDep
from bso.modules.capabilities.registry import Entry, availability, load_registry
from bso.modules.catalogue.router import ProvidersConfigDep

router = APIRouter(tags=["ways-of-knowing"])


class Requirements(BaseModel):
    """All optional. They shape recommendations; they never rewrite the person's wording."""
    place: str | None = Field(default=None, max_length=200)
    time: str | None = Field(default=None, max_length=200)
    observable_property: str | None = Field(default=None, max_length=60)
    scale: str | None = Field(default=None, max_length=120)
    missing_evidence: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(default_factory=list, max_length=10)


class QuestionVersionRequest(BaseModel):
    question_text: str = Field(..., min_length=1, max_length=2000)
    requirements: Requirements | None = None


@router.post("/api/v1/investigations/{investigation_id}/questions", status_code=201)
async def add_question_version(investigation_id: UUID, body: QuestionVersionRequest, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "write", lock=True)
    req = body.requirements
    if req and req.observable_property and req.observable_property not in load_registry().properties:
        raise HTTPException(status_code=422, detail=f"unknown observable property {req.observable_property!r}")
    row = (await db.execute(
        text("""
            INSERT INTO bso.investigation_question (investigation_id, question_text, version_number, requirements)
            SELECT CAST(:inv AS uuid), :q, COALESCE(MAX(version_number), 0) + 1, CAST(:req AS jsonb)
            FROM bso.investigation_question WHERE investigation_id = CAST(:inv AS uuid)
            RETURNING id, version_number
        """),
        {"inv": str(investigation_id), "q": body.question_text, "req": req.model_dump_json() if req else None},
    )).one()
    return {"question_id": str(row.id), "version_number": row.version_number}


def pathway(e: Entry) -> str:
    """Screen 05 card each method belongs to (05-redesign-storyboard): one rule, used by both endpoints."""
    if e.kind == "measurement":
        return "remote_sensing" if e.provider else "field_measurement"
    return {"ecological_survey": "ecological", "situated": "situated", "creative": "creative"}[e.kind]


def _entry_out(e: Entry, avail: str) -> dict[str, Any]:
    return {**e.model_dump(exclude={"provider", "collection"}), "availability": avail, "pathway": pathway(e)}


_THRESHOLD_SHARE = 0.20
SIGNAL_POLICY = {"id": "wok-signals/1", "status": "NOT_VALIDATED", "threshold_share": _THRESHOLD_SHARE,
                 "note": "A signal is 'present' when the computed share is at least the threshold. The threshold is a provisional engineering "
                         "value, not a validated scientific cut-off. 'absent' only describes the assessed scene, never the place."}
SIGNAL_LABELS = {"obscured": "Part of the area could not be used in the assessed optical scene (obscured, unusable or quality unknown)",
                 "coverage_gap": "Part of the area was not observed (no data or outside the scene footprint)",
                 "temporal_gaps": "Gaps between acquisitions in the searched period",
                 "resolution": "Finer detail than the nominal grid may matter"}
# Question-requirement chips the Question Lab offers, mapped deterministically. Anything else is kept and shown, never interpreted.
CHIP_SIGNALS = {"higher-resolution imagery": "resolution", "longer time series": "temporal_gaps"}
CHIP_PROPERTIES = {"water quality": "water_quality", "biodiversity": "biodiversity"}


def _signal(sid: str, state: str, basis: str, detail: str) -> dict[str, Any]:
    return {"id": sid, "label": SIGNAL_LABELS[sid], "state": state, "basis": basis, "detail": detail}


def _derive_signals(shares: dict[str, float] | None, scene: str | None, temporal: Any, requirements: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Pure, deterministic: computed results first; the person's own stated needs second; otherwise 'unknown' (never zero)."""
    th = _THRESHOLD_SHARE
    out: list[dict[str, Any]] = []
    chips = {str(m).strip().lower() for m in (requirements or {}).get("missing_evidence", [])}
    for sid, keys in (("obscured", ("obscured", "invalid_for_method", "unknown")), ("coverage_gap", ("nodata", "outside_footprint"))):
        if shares is None:
            out.append(_signal(sid, "unknown", "none", "No missing-map assessment for this area."))
        else:
            v = sum(float(shares.get(k) or 0) for k in keys)
            out.append(_signal(sid, "present" if v >= th else "absent", "computed",
                               f"{v * 100:.0f}% of the area in the missing-map assessment of the scene of {scene or 'unknown date'}."))
    if temporal is None:
        t = _signal("temporal_gaps", "unknown", "none", "Temporal availability has not been assessed for this area.")
    elif temporal.gap_count is None:
        t = _signal("temporal_gaps", "unknown", "none", f"The temporal search was {temporal.outcome}; no gap claim is made.")
    else:
        t = _signal("temporal_gaps", "present" if temporal.gap_count > 0 else "absent", "computed",
                    f"{temporal.gap_count} gap(s) longer than the nominal revisit, longest {temporal.longest_gap_days or 0} days (assessed {temporal.retrieved_at:%Y-%m-%d}).")
    out.append(t)
    res = _signal("resolution", "unknown", "none", "Effective resolution is not measured here.")
    if "higher-resolution imagery" in chips:
        res = _signal("resolution", "present", "user_stated", "You named higher-resolution imagery as missing evidence.")
    out.append(res)
    if "longer time series" in chips and t["state"] != "present":
        t.update(state="present", basis="user_stated", detail=t["detail"] + " You named a longer time series as missing evidence.")
    return out


def _recommend(observable_property: str | None, providers: Any, evidence: list[dict[str, Any]], spatial: int | None,
               signals: list[dict[str, Any]] | None = None, requirements: dict[str, Any] | None = None) -> dict[str, Any]:
    reg = load_registry()
    if observable_property is not None and observable_property not in reg.properties:
        raise HTTPException(status_code=422, detail=f"unknown observable property {observable_property!r}")
    matching = [(e, availability(e, providers)) for e in reg.entries
                if observable_property is None or observable_property in e.observable_properties]
    active = {x["id"]: x for x in (signals or []) if x["state"] == "present"}

    def out(e: Entry, a: str) -> dict[str, Any]:
        d = _entry_out(e, a)
        d["rationale"] = [{"signal": k, "basis": active[k]["basis"], "text": f"May help with: {active[k]['label']}. {active[k]['detail']}"} for k in e.addresses if k in active]
        return d

    def pick(*av: str) -> list[dict[str, Any]]:
        rows = [out(e, a) for e, a in matching if a in av]
        return sorted(rows, key=lambda r: -len(r["rationale"]))  # stable: methods that address a present signal first
    unresolved: list[str] = []
    if observable_property is None:
        unresolved.append("No observable property is chosen, so methods are not narrowed to the question.")
    elif not matching:
        unresolved.append(f"No registered method is known to inform “{reg.properties[observable_property]}”. This is unresolved, not impossible.")
    if observable_property and not pick("connected"):
        unresolved.append("No connected data source is known to inform this property; absence of a source is not absence of the phenomenon.")
    return {
        "registry": {"version": reg.version, "digest": reg.digest, "validation_status": reg.validation_status, "validation_note": reg.validation_note},
        "observable_property": observable_property,
        "properties": reg.properties,
        # What the recommendation actually used. Temporal gaps and missingness class shares are NOT inputs (not persisted / not read).
        "inputs": {"evidence_count": len(evidence), "spatial_missingness_assessments": spatial,
                   "used": ["observable_property", "connected_source_configuration"]
                           + (["registered_evidence_count", "missingness_class_shares", "temporal_gap_assessment", "structured_requirements_missing_evidence"] if spatial is not None else []),
                   "not_used": ["question_text (free text is stored and shown, not interpreted)", "requirement_scale_time_place (shown, not interpreted)"]
                               + ([] if spatial is not None else ["missingness_class_shares", "temporal_gap_assessment (no saved area)"])},
        "grounding": "investigation" if any(x["basis"] == "computed" for x in (signals or [])) else "general",
        "signals": signals or [], "signal_policy": SIGNAL_POLICY,
        "requirements": requirements,
        "suggested_properties": sorted({v for c in (requirements or {}).get("missing_evidence", []) if (v := CHIP_PROPERTIES.get(str(c).strip().lower()))}),
        "existing_evidence": evidence,
        "all_methods": [out(e, a) for e, a in matching],
        "potentially_relevant_datasets": pick("connected"),
        "complementary_methods_not_connected": pick("not_connected"),
        "needs_fieldwork": pick("needs_fieldwork"),
        "collaboration_opportunities": pick("participation"),
        "unresolved": unresolved,
    }


@router.get("/api/v1/ways-of-knowing")
async def ways_of_knowing_public(
    providers: ProvidersConfigDep, observable_property: Annotated[str | None, Query(max_length=60)] = None,
) -> dict[str, Any]:
    """Guest projection: registry + connected-source configuration only; no investigation, no private data."""
    return _recommend(observable_property, providers, [], None)


@router.get("/api/v1/investigations/{investigation_id}/ways-of-knowing")
async def ways_of_knowing(
    investigation_id: UUID, db: DbDep, actor: OptionalActorDep, providers: ProvidersConfigDep,
    observable_property: Annotated[str | None, Query(max_length=60)] = None,
) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "read")
    evidence = (await db.execute(
        text("""
            SELECT e.id, e.title, e.evidence_kind, e.epistemic_class::text AS epistemic_class
            FROM bso.investigation_evidence ie JOIN bso.evidence e ON e.id = ie.evidence_id
            WHERE ie.investigation_id = CAST(:inv AS uuid) ORDER BY e.title, e.id LIMIT 100
        """), {"inv": str(investigation_id)},
    )).fetchall()
    assessed = (await db.execute(
        text("""
            SELECT COUNT(*) FILTER (WHERE x.operation_name = 'missingness') AS spatial
            FROM bso.processing_job j JOIN bso.processing_experiment x ON x.id = j.experiment_id
            WHERE j.investigation_id = CAST(:inv AS uuid) AND j.status = 'SUCCEEDED'
        """), {"inv": str(investigation_id)},
    )).one()
    ev = [{"id": str(r.id), "title": r.title, "evidence_kind": r.evidence_kind, "epistemic_class": r.epistemic_class} for r in evidence]
    mm = (await db.execute(
        text("""
            SELECT pm.manifest_content->'method'->'assessment'->'class_share' AS shares,
                   pm.manifest_content->'method'->'scope'->>'acquired_at' AS scene
            FROM bso.processing_manifest pm
            JOIN bso.processing_job pj ON pj.id = pm.processing_job_id AND pj.status = 'SUCCEEDED'
            JOIN bso.processing_experiment pe ON pe.id = pj.experiment_id
            WHERE pe.investigation_id = CAST(:inv AS uuid) AND pe.operation_name = 'missingness'
            ORDER BY pm.published_at DESC LIMIT 1
        """), {"inv": str(investigation_id)},
    )).fetchone()
    ta = (await db.execute(
        text("""SELECT outcome, gap_count, longest_gap_days, retrieved_at FROM bso.temporal_assessment
                WHERE investigation_id = CAST(:inv AS uuid) ORDER BY retrieved_at DESC LIMIT 1"""), {"inv": str(investigation_id)},
    )).fetchone()
    rq = (await db.execute(
        text("""SELECT requirements FROM bso.investigation_question WHERE investigation_id = CAST(:inv AS uuid)
                ORDER BY version_number DESC LIMIT 1"""), {"inv": str(investigation_id)},
    )).fetchone()
    reqs = rq.requirements if rq else None
    signals = _derive_signals(mm.shares if mm else None, mm.scene if mm else None, ta, reqs)
    return _recommend(observable_property, providers, ev, assessed.spatial, signals, reqs)

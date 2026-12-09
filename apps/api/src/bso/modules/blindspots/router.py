"""M06-S2: POST /api/v1/investigations/{id}/temporal-availability.

The server runs the catalogue search itself over the investigation's current AOI (discovery is
stateless, and a client-posted result could not say whether it was complete). No cloud filter:
gaps must reflect what the catalogue holds, and scene cloud cover is not AOI usability. A provider
failure is returned as data (200), because it is one of the things this assessment reports.
Not persisted: the response is the record (policy, endpoint, trace, retrieval time, outcome).
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text

from bso import admission, policy
from bso.auth import ActorDep
from bso.config import settings
from bso.db.session import DbDep
from bso.modules.blindspots import temporal
from bso.modules.catalogue.domain import SearchCriteria
from bso.modules.catalogue.router import DatetimeRange, ProvidersConfigDep
from bso.modules.catalogue.stac_adapter import (
    ProviderError,
    ProviderTimeoutError,
    StacCatalogueProvider,
)

log = logging.getLogger(__name__)
router = APIRouter(tags=["blind-spots"])


class QuestionPeriod(BaseModel):
    label: str = Field(..., min_length=1, max_length=120)
    start: str
    end: str


class TemporalRequest(BaseModel):
    provider: str
    collection: str
    datetime: DatetimeRange
    periods: list[QuestionPeriod] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def periods_inside_window(self) -> TemporalRequest:
        s, e = admission.parse_instant(self.datetime.start), admission.parse_instant(self.datetime.end)
        for p in self.periods:
            ps, pe = admission.parse_instant(p.start), admission.parse_instant(p.end)
            if not s <= ps <= pe <= e:
                raise ValueError(f"period {p.label!r} must lie inside the search window, start before end")
        return self


@router.post("/api/v1/investigations/{investigation_id}/temporal-availability",
             dependencies=[admission.rate_limit("discovery", lambda: admission.Limit(
                 settings.discovery_per_minute, settings.discovery_per_minute))])
async def temporal_availability(investigation_id: UUID, body: TemporalRequest, db: DbDep,
                                actor: ActorDep, providers: ProvidersConfigDep) -> dict[str, Any]:
    await policy.require_investigation(db, actor, investigation_id, "write")  # it records an assessment
    try:
        provider_cfg = providers.get(body.provider)
        collection = provider_cfg.collection(body.collection)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"error": "provider_or_collection_unavailable", "message": str(exc)}) from exc

    aoi = (await db.execute(text("""
        SELECT id, ST_AsGeoJSON(geometry) AS geojson FROM bso.area_of_interest
        WHERE investigation_id = CAST(:inv AS uuid) ORDER BY version_number DESC LIMIT 1
    """), {"inv": str(investigation_id)})).fetchone()
    if aoi is None:
        raise HTTPException(status_code=409, detail="Set an investigation area first")

    start, end = admission.parse_instant(body.datetime.start), admission.parse_instant(body.datetime.end)
    # Registered scenes of the same product family, from any provider: the same acquisition (T03)
    # registered from another archive is still an acquisition.
    same_family = [(k, c.id) for k, p in providers.providers.items() for c in p.collections.values()
                   if c.product_family == collection.product_family]
    regs = (await db.execute(text("""
        SELECT ev.id::text AS version_id, acq.acquisition_start, acq.identity_key, src.provider_name, src.collection_id
        FROM bso.investigation_evidence_version iev
        JOIN bso.evidence_version ev ON ev.id = iev.evidence_version_id
        JOIN bso.evidence e ON e.id = ev.evidence_id
        JOIN bso.external_source src ON src.id = e.source_external_source_id
        JOIN bso.acquisition acq ON acq.id = ev.acquisition_id
        WHERE iev.investigation_id = CAST(:inv AS uuid)
    """), {"inv": str(investigation_id)})).fetchall()
    registered = [temporal.Registered(r.version_id, r.acquisition_start, r.identity_key)
                  for r in regs if (r.provider_name, r.collection_id) in same_family and r.acquisition_start]

    # Latest successful missingness assessment per scene, on the current AOI only.
    shares = (await db.execute(text("""
        SELECT DISTINCT ON (vid) vid, valid FROM (
            SELECT pm.manifest_content->'method'->'scope'->>'evidence_version_id' AS vid,
                   pm.manifest_content->'method'->'assessment'->'class_share'->>'valid' AS valid,
                   pm.published_at
            FROM bso.processing_manifest pm
            JOIN bso.processing_job pj ON pj.id = pm.processing_job_id AND pj.status = 'SUCCEEDED'
            JOIN bso.processing_experiment pe ON pe.id = pj.experiment_id
            WHERE pe.investigation_id = CAST(:inv AS uuid) AND pe.operation_name = 'missingness'
              AND pe.aoi_version_id = CAST(:aoi AS uuid)
        ) m WHERE vid IS NOT NULL ORDER BY vid, published_at DESC
    """), {"inv": str(investigation_id), "aoi": str(aoi.id)})).fetchall()
    valid_share = {s.vid: float(s.valid) if s.valid is not None else None for s in shares}

    trace_id = str(uuid.uuid4())
    criteria = SearchCriteria(provider_id=body.provider, collection_key=body.collection, aoi=json.loads(aoi.geojson),
                              datetime_start=body.datetime.start, datetime_end=body.datetime.end,
                              max_items=provider_cfg.max_items)
    failure: dict[str, str] | None = None
    items: list[temporal.Seen] = []
    try:
        async with admission.upstream_slot():
            page = await StacCatalogueProvider(body.provider, provider_cfg).search(criteria)
        items = [temporal.Seen(admission.parse_instant(c.acquired_at), c.acquisition_key) for c in page.items]
        outcome = "truncated" if page.truncated else "complete" if page.items else "no_matches"
    except ProviderTimeoutError as exc:
        log.warning("temporal_availability trace=%s timeout: %s", trace_id, exc)
        outcome, failure = "provider_failure", {"error": "provider_timeout", "message": str(exc)}
    except ProviderError as exc:
        log.warning("temporal_availability trace=%s provider error: %s", trace_id, exc)
        outcome, failure = "provider_failure", {"error": "provider_error", "message": str(exc)}

    result = temporal.assess(
        start=start, end=end, policy=temporal.POLICIES.get(collection.product_family), outcome=outcome,
        failure=failure, items=items, registered=registered, valid_share=valid_share,
        periods=[temporal.Period(p.label, admission.parse_instant(p.start), admission.parse_instant(p.end))
                 for p in body.periods])
    mo = result.get("missing_opportunities", {})
    gaps = mo.get("gaps", []) if mo.get("status") == "assessed" else None
    await db.execute(text("""
        INSERT INTO bso.temporal_assessment (investigation_id, aoi_version_id, trace_id, provider, collection, outcome,
            window_start, window_end, policy_id, gap_status, gap_count, longest_gap_days)
        VALUES (CAST(:inv AS uuid), CAST(:aoi AS uuid), :trace, :prov, :coll, :outcome, :ws, :we, :pol, :gs, :gc, :lg)
    """), {"inv": str(investigation_id), "aoi": str(aoi.id), "trace": trace_id, "prov": body.provider, "coll": collection.id,
           "outcome": outcome, "ws": start, "we": end, "pol": (result.get("policy") or {}).get("id"),
           "gs": str(mo.get("status")), "gc": None if gaps is None else len(gaps),
           "lg": None if not gaps else max(int(g["days"]) for g in gaps)})
    return {**result, "record": {
        "trace_id": trace_id, "retrieved_at": datetime.now(UTC).isoformat(), "provider": body.provider,
        "provider_endpoint": provider_cfg.endpoint, "collection": collection.id, "aoi_version_id": str(aoi.id),
        "max_items": provider_cfg.max_items, "cloud_filter": "not_applied",
        "registered_scenes_considered": len(registered), "assessments_considered": len(valid_share)}}

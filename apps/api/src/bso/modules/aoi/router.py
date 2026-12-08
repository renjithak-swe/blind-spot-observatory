"""AOI check — POST /api/v1/aoi/validate (M03-S1).

The one place the client learns whether an area is usable: the server canonicalises it and says
whether it is small enough for discovery and, per method, for analysis. The client repeats none
of these rules. The geometry travels in the request body, never in a URL (T31). Nothing is stored.

Three limits stay separate (owner batch §7): discovery (`max_aoi_km2`), method
(`analysis_max_km2` per operation) and infrastructure (the pixel budget at job creation).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from bso import admission
from bso.config import settings

router = APIRouter(prefix="/api/v1/aoi", tags=["aoi"])

_limit = admission.peer_rate_limit(
    "aoi-validate", lambda: admission.Limit(settings.aoi_validate_per_minute, settings.aoi_validate_per_minute))


class AoiValidateRequest(BaseModel):
    geometry: dict[str, Any]


class Eligibility(BaseModel):
    eligible: bool
    max_km2: float


class AoiValidateResponse(BaseModel):
    geometry: dict[str, Any]  # canonical form: what an investigation would store
    area_km2: float
    bbox: list[float]  # west, south, east, north
    discovery: Eligibility
    analysis: dict[str, Eligibility]  # by operation name


@router.post("/validate", response_model=AoiValidateResponse, dependencies=[_limit])
async def validate(body: AoiValidateRequest) -> AoiValidateResponse:
    try:
        facts = admission.aoi_facts(body.geometry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    polygonal = facts.canonical["type"] in ("Polygon", "MultiPolygon")
    return AoiValidateResponse(
        geometry=facts.canonical,
        area_km2=round(facts.area_km2, 6),
        bbox=list(facts.bbox),
        discovery=Eligibility(eligible=True, max_km2=settings.max_aoi_km2),
        analysis={op: Eligibility(eligible=polygonal and facts.area_km2 <= km2, max_km2=km2)
                  for op, km2 in settings.analysis_max_km2.items()},
    )

"""M10: validated content for the four contribution pathways (Screens 07-10).

A draft whose content carries `pathway` is checked here: strict keys, bounded lengths, closed vocabularies
and the contribution type / epistemic class combinations the pathway allows. Free text is stored as text and
rendered as text. An ecological "NOT_DETECTED" means surveyed with no evidence found; it is never "absent",
and NOT_SURVEYED / UNKNOWN are separate states (invariant: non-detection is not absence; unknown is not zero).
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

Short = Field(default=None, max_length=200)


class _P(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FieldNotebook(_P):
    pathway: Literal["field_notebook"]
    motive: Literal["CHANGED", "UNUSUAL", "MEMORY", "MISMATCH", "OTHER"]
    account: str = Field(max_length=500)
    observed_period: str | None = Field(default=None, max_length=100)


class ResearchStudio(_P):
    pathway: Literal["research_studio"]
    kind: Literal["METHODOLOGICAL_LIMITATION", "CHALLENGE_INTERPRETATION", "INDEPENDENT_MEASUREMENT", "REPRODUCIBLE_ANALYSIS", "ALTERNATIVE_QUESTION"]
    title: str = Field(max_length=200)
    account: str = Field(max_length=2000)  # summary
    methodology: str | None = Field(default=None, max_length=4000)
    implications: str | None = Field(default=None, max_length=2000)
    next_steps: str | None = Field(default=None, max_length=2000)


class BeyondVisible(_P):
    pathway: Literal["beyond_visible"]
    medium: Literal["VISUAL", "SOUND", "PHOTO_FILM", "STORY", "INSTALLATION", "SENSING"]
    account: str = Field(max_length=500)  # artist statement
    rights_confirmed: bool = False


class Observation(_P):
    group: str = Field(max_length=60)
    taxon: str = Field(max_length=100)
    state: Literal["OBSERVED", "NOT_DETECTED", "NOT_SURVEYED", "UNKNOWN"]
    note: str | None = Field(default=None, max_length=300)


class LivingSystems(_P):
    pathway: Literal["living_systems"]
    survey_area: str = Field(max_length=200)
    method: Literal["VISUAL_TRANSECT", "POINT_COUNT", "OPPORTUNISTIC", "OTHER"]
    duration_minutes: int | None = Field(default=None, ge=0, le=1440)
    observers: int | None = Field(default=None, ge=1, le=100)
    design: str | None = Field(default=None, max_length=500)
    protect_sensitive: bool = True
    observations: list[Observation] = Field(default_factory=list, max_length=50)


# pathway -> (model, allowed contribution types, allowed epistemic classes)
PATHWAYS: dict[str, tuple[type[_P], set[str], set[str]]] = {
    "field_notebook": (FieldNotebook, {"OBSERVATION"}, {"SITUATED"}),
    "research_studio": (ResearchStudio, {"OBSERVATION", "INTERPRETATION", "CHALLENGE", "PROPOSAL"}, {"EMPIRICAL", "INFERRED", "SPECULATIVE"}),
    "beyond_visible": (BeyondVisible, {"NARRATIVE"}, {"SITUATED", "SPECULATIVE"}),
    "living_systems": (LivingSystems, {"OBSERVATION"}, {"SITUATED", "EMPIRICAL"}),
}


def validate(content: dict[str, Any], contribution_type: str, epistemic_class: str) -> None:
    """No-op for content without a pathway (the generic draft); 422 for any violation."""
    name = content.get("pathway")
    if name is None:
        return
    spec = PATHWAYS.get(name) if isinstance(name, str) else None
    if spec is None:
        raise HTTPException(status_code=422, detail="Unknown contribution pathway")
    model, types, classes = spec
    if contribution_type not in types or epistemic_class not in classes:
        raise HTTPException(status_code=422, detail=f"This pathway accepts types {sorted(types)} and classes {sorted(classes)}")
    try:
        model.model_validate(content)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=[{"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()]) from exc


_REQUIRED = {
    "field_notebook": [("account", "Describe what you noticed in your own words.")],
    "research_studio": [("title", "Give the contribution a title."), ("account", "Write a summary.")],
    "beyond_visible": [("account", "Write your artist statement."), ("rights_confirmed", "Confirm you are the creator or have the right to share this work.")],
    "living_systems": [("survey_area", "Name the survey area.")],
}


def missing(content: dict[str, Any]) -> list[str]:
    """Plain-language reasons a pathway draft cannot be submitted yet."""
    out = []
    for key, why in _REQUIRED.get(str(content.get("pathway")), []):
        v = content.get(key)
        if not (v is True or (isinstance(v, str) and v.strip())):
            out.append(why)
    return out

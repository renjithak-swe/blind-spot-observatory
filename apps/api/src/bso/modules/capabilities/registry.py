"""Versioned capability registry (M07): what each way of knowing can potentially inform.

A static, validated file loaded once, like providers.toml; no AI. An entry is a potential method,
never evidence that data exists. Availability is derived from the provider config, not stored.
Measurement and ecological entries carry limits and inference bounds; situated and creative ones
carry none, because they are not measurements and must not be forced into measurement categories.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, model_validator

from bso.modules.catalogue.providers import ProvidersConfig

Kind = Literal["measurement", "ecological_survey", "situated", "creative"]
Availability = Literal["connected", "not_connected", "needs_fieldwork", "participation"]
_PATH = Path(__file__).with_name("registry.json")


class Entry(BaseModel):
    id: str
    kind: Kind
    label: str
    provider: str | None = None
    collection: str | None = None
    observable_properties: list[str]
    mechanism: str
    spatial_support: str
    temporal_support: str
    preconditions: list[str]
    limitations: list[str]
    supported_inference: list[str]
    unsupported_inference: list[str]
    evidence_requirements: list[str]
    references: list[str]
    # Signals this method can help with (see router.SIGNALS). Registry content, NOT_VALIDATED like the rest.
    addresses: list[Literal["obscured", "coverage_gap", "temporal_gaps", "resolution"]] = []

    @model_validator(mode="after")
    def non_measurements_have_no_measurement_claims(self) -> Entry:
        if self.kind in ("situated", "creative") and (self.supported_inference or self.unsupported_inference or self.limitations):
            raise ValueError(f"{self.id}: situated and creative entries carry no measurement-style inference or limits")
        return self


class Registry(BaseModel):
    version: str
    validation_status: Literal["NOT_VALIDATED", "REVIEWED"]
    validation_note: str
    properties: dict[str, str]
    entries: list[Entry]
    digest: str = ""

    @model_validator(mode="after")
    def entries_use_known_properties(self) -> Registry:
        for e in self.entries:
            unknown = set(e.observable_properties) - set(self.properties)
            if unknown:
                raise ValueError(f"{e.id}: unknown observable properties {sorted(unknown)}")
        return self


@lru_cache(maxsize=1)
def load_registry() -> Registry:
    raw = _PATH.read_bytes()
    reg = Registry.model_validate(json.loads(raw))
    reg.digest = hashlib.sha256(raw).hexdigest()
    return reg


def availability(e: Entry, providers: ProvidersConfig) -> Availability:
    if e.kind in ("situated", "creative"):
        return "participation"
    if e.kind == "ecological_survey" or e.provider is None:
        return "needs_fieldwork"
    cfg = providers.providers.get(e.provider)
    if cfg is not None and cfg.enabled and (e.collection is None or e.collection in cfg.collections):
        return "connected"
    return "not_connected"

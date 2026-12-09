"""Canonical config hash and request fingerprint for processing idempotency."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID


def config_hash(
    operation_name: str,
    operation_version: str,
    parameters: dict[str, Any],
    input_version_ids: list[UUID],
    aoi_version_id: UUID | None,
    ordered: bool = False,
) -> str:
    """SHA-256 of the canonical experiment definition. `ordered`: the operation gives its inputs
    roles by position (ndvi_difference: earlier, later), so their order is part of the definition.

    Two experiments with the same hash have the same computational definition;
    their scientific identities (IDs) remain distinct.
    """
    canonical = {
        "operation": operation_name,
        "version": operation_version,
        "parameters": parameters,
        "inputs": [str(v) for v in input_version_ids] if ordered else sorted(str(v) for v in input_version_ids),
        "aoi": str(aoi_version_id) if aoi_version_id else None,
    }
    return hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def request_fingerprint(body: dict[str, Any]) -> str:
    """SHA-256 of the request body used for idempotency replay detection."""
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()

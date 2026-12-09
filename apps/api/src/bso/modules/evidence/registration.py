"""Evidence registration use case.

Registers a STAC catalogue item as evidence in an investigation.
The external provider is re-fetched here (server-authoritative); client only
supplies a lookup key (item_id). Persistence is atomic within one transaction.

Idempotency (shortcut): natural-key — same (investigation, evidence) pair returns
existing version without creating a duplicate. No Idempotency-Key table (PO-013 follow-up).

SQL note: avoid :param::type casts — SQLAlchemy's text() parser leaves them
unsubstituted when asyncpg expects $N positional params, causing syntax errors.
Use CAST(:param AS type) or omit the cast (PostgreSQL coerces implicitly).
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bso.modules.catalogue.domain import acquisition_key

log = logging.getLogger(__name__)


class InvestigationNotFound(Exception):
    pass


class ProviderItemNotFound(Exception):
    pass


@dataclass
class RegistrationResult:
    evidence_id: UUID
    evidence_version_id: UUID
    version_number: int
    was_new_version: bool   # False when idempotent repeat registration


def _canonical_checksum(item_dict: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(item_dict, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


async def register_evidence(
    *,
    db: AsyncSession,
    investigation_id: UUID,
    provider_id: str,
    collection_key: str,
    provider_item_id: str,
    notes: str | None,
    candidate: Any,       # CatalogueCandidate from stac_adapter
    provider_cfg: Any,    # ProviderConfig from providers module
    licence: dict[str, Any] | None = None,  # collection licence as fetched for this registration
) -> RegistrationResult:
    """Register (or idempotently re-register) a catalogue item as evidence.

    The caller must have already fetched `candidate` from the provider BEFORE
    opening the transaction (slow external call outside DB lock).
    """
    inv_id_str = str(investigation_id)

    # ----- validate investigation -----
    row = await db.execute(
        text("SELECT id FROM bso.investigation WHERE id = CAST(:id AS uuid)"),
        {"id": inv_id_str},
    )
    if row.fetchone() is None:
        raise InvestigationNotFound(inv_id_str)

    item_dict: dict[str, Any] = candidate.raw_item
    checksum = _canonical_checksum(item_dict)
    collection_id = provider_cfg.collection(collection_key).id

    # ----- upsert external_source -----
    await db.execute(
        text("""
            INSERT INTO bso.external_source
                (provider_name, catalogue_name, catalogue_endpoint, collection_id, access_mode)
            VALUES (:pname, :cname, :endpoint, :coll, 'PUBLIC')
            ON CONFLICT (provider_name, catalogue_name, catalogue_endpoint, collection_id)
            DO NOTHING
        """),
        {
            "pname": provider_id,
            "cname": provider_id,
            "endpoint": provider_cfg.endpoint,
            "coll": collection_id,
        },
    )
    src_row = await db.execute(
        text("""
            SELECT id FROM bso.external_source
            WHERE provider_name = :pname
              AND catalogue_name = :cname
              AND catalogue_endpoint = :endpoint
              AND collection_id = :coll
        """),
        {
            "pname": provider_id,
            "cname": provider_id,
            "endpoint": provider_cfg.endpoint,
            "coll": collection_id,
        },
    )
    source_id: str = str(src_row.scalar_one())

    # ----- find or create snapshot -----
    latest_snap = await db.execute(
        text("""
            SELECT id, snapshot_checksum, snapshot_number
            FROM bso.catalogue_item_snapshot
            WHERE external_source_id = CAST(:src AS uuid)
              AND external_item_id = :item
            ORDER BY snapshot_number DESC LIMIT 1
        """),
        {"src": source_id, "item": provider_item_id},
    )
    latest_snap_row = latest_snap.fetchone()

    if latest_snap_row and latest_snap_row.snapshot_checksum == checksum:
        snapshot_id = str(latest_snap_row.id)
    else:
        next_num = (latest_snap_row.snapshot_number + 1) if latest_snap_row else 1
        new_snap = await db.execute(
            text("""
                INSERT INTO bso.catalogue_item_snapshot
                    (external_source_id, external_item_id, snapshot_number,
                     metadata, snapshot_checksum)
                VALUES (CAST(:src AS uuid), :item, :num,
                        CAST(:meta AS jsonb), :csum)
                RETURNING id
            """),
            {
                "src": source_id,
                "item": provider_item_id,
                "num": next_num,
                "meta": json.dumps(item_dict),
                "csum": checksum,
            },
        )
        snapshot_id = str(new_snap.scalar_one())

    # ----- find or create evidence (by source identity, atomic) -----
    title = f"{provider_id} / {collection_key} / {provider_item_id}"
    await db.execute(
        text("""
            INSERT INTO bso.evidence
                (title, evidence_kind, epistemic_class, review_state,
                 source_external_source_id, source_external_item_id)
            VALUES (:title,
                    'SOURCE_OBSERVATION',
                    'EMPIRICAL',
                    'NOT_REVIEWED',
                    CAST(:src_id AS uuid), :item_id)
            ON CONFLICT (source_external_source_id, source_external_item_id)
                WHERE source_external_source_id IS NOT NULL
                  AND source_external_item_id IS NOT NULL
            DO NOTHING
        """),
        {"title": title, "src_id": source_id, "item_id": provider_item_id},
    )
    ev_row = await db.execute(
        text("""
            SELECT id FROM bso.evidence
            WHERE source_external_source_id = CAST(:src_id AS uuid)
              AND source_external_item_id = :item_id
        """),
        {"src_id": source_id, "item_id": provider_item_id},
    )
    evidence_id = str(ev_row.scalar_one())

    # ----- idempotency: this investigation's own version of the evidence, if it has one -----
    # (never another investigation's version: those carry its notes and assets)
    existing_link = await db.execute(
        text("""
            SELECT ev.id, ev.version_number
            FROM bso.investigation_evidence_version iev
            JOIN bso.evidence_version ev ON ev.id = iev.evidence_version_id
            WHERE iev.investigation_id = CAST(:inv_id AS uuid)
              AND ev.evidence_id = CAST(:ev_id AS uuid)
            ORDER BY ev.version_number DESC LIMIT 1
        """),
        {"inv_id": inv_id_str, "ev_id": evidence_id},
    )
    link_row = existing_link.fetchone()
    if link_row is not None:
        return RegistrationResult(
            evidence_id=UUID(evidence_id),
            evidence_version_id=UUID(str(link_row.id)),
            version_number=link_row.version_number,
            was_new_version=False,
        )

    # ----- lock evidence row for version-number allocation -----
    await db.execute(
        text("SELECT id FROM bso.evidence WHERE id = CAST(:id AS uuid) FOR UPDATE"),
        {"id": evidence_id},
    )
    version_num_row = await db.execute(
        text("""
            SELECT COALESCE(MAX(version_number), 0) + 1 AS next_num
            FROM bso.evidence_version
            WHERE evidence_id = CAST(:ev_id AS uuid)
        """),
        {"ev_id": evidence_id},
    )
    version_number: int = version_num_row.scalar_one()

    # ----- insert acquisition -----
    platform = candidate.platform.value
    instrument = candidate.instrument.value
    # asyncpg requires datetime objects for timestamptz columns, not strings
    raw_dt = candidate.acquired_at
    acq_dt: datetime | None = None
    if raw_dt:
        try:
            acq_dt = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
        except ValueError:
            acq_dt = None
    footprint_json = json.dumps(candidate.footprint) if candidate.footprint else None

    if footprint_json:
        acq_result = await db.execute(
            text("""
                INSERT INTO bso.acquisition
                    (platform, instrument, acquisition_start, footprint, source_properties, identity_key)
                VALUES (:platform, :instrument, :acq_dt,
                        ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(:footprint), 4326)),
                        CAST(:props AS jsonb), :key)
                RETURNING id
            """),
            {
                "platform": platform,
                "instrument": json.dumps(instrument) if isinstance(instrument, list) else instrument,
                "acq_dt": acq_dt,
                "footprint": footprint_json,
                "props": json.dumps(candidate.provider_metadata),
                "key": acquisition_key(candidate.provider_metadata),
            },
        )
    else:
        acq_result = await db.execute(
            text("""
                INSERT INTO bso.acquisition
                    (platform, instrument, acquisition_start, source_properties, identity_key)
                VALUES (:platform, :instrument, :acq_dt, CAST(:props AS jsonb), :key)
                RETURNING id
            """),
            {
                "platform": platform,
                "instrument": json.dumps(instrument) if isinstance(instrument, list) else instrument,
                "acq_dt": acq_dt,
                "props": json.dumps(candidate.provider_metadata),
                "key": acquisition_key(candidate.provider_metadata),
            },
        )
    acquisition_id = str(acq_result.scalar_one())

    # ----- insert evidence_version -----
    ver_result = await db.execute(
        text("""
            INSERT INTO bso.evidence_version
                (evidence_id, version_number, acquisition_id,
                 source_snapshot_id, version_description, source_licence)
            VALUES (CAST(:ev_id AS uuid), :vnum,
                    CAST(:acq_id AS uuid), CAST(:snap_id AS uuid), :desc, CAST(:licence AS jsonb))
            RETURNING id
        """),
        {
            "ev_id": evidence_id,
            "vnum": version_number,
            "acq_id": acquisition_id,
            "snap_id": snapshot_id,
            "desc": notes,
            "licence": json.dumps(licence) if licence is not None else None,
        },
    )
    version_id = str(ver_result.scalar_one())

    # ----- insert evidence_assets -----
    for asset in candidate.assets:
        await db.execute(
            text("""
                INSERT INTO bso.evidence_asset
                    (evidence_version_id, asset_key, media_type, roles,
                     canonical_href, storage_mode, asset_metadata)
                VALUES (CAST(:vid AS uuid), :key, :mtype,
                        :roles,
                        :href, 'EXTERNAL_REFERENCE',
                        CAST(:meta AS jsonb))
                ON CONFLICT (evidence_version_id, asset_key) DO NOTHING
            """),
            {
                "vid": version_id,
                "key": asset.key,
                "mtype": asset.media_type,
                "roles": list(asset.roles or []),  # asyncpg needs Python list for text[]
                "href": asset.href,
                "meta": json.dumps(asset.extra or {}),
            },
        )

    # ----- scope the new version to this investigation (policy.evidence_version_visible) -----
    await db.execute(
        text("""
            INSERT INTO bso.investigation_evidence_version (investigation_id, evidence_version_id)
            VALUES (CAST(:inv_id AS uuid), CAST(:vid AS uuid))
        """),
        {"inv_id": inv_id_str, "vid": version_id},
    )

    # ----- create investigation_evidence link -----
    await db.execute(
        text("""
            INSERT INTO bso.investigation_evidence
                (investigation_id, evidence_id, relationship_context)
            VALUES (CAST(:inv_id AS uuid), CAST(:ev_id AS uuid), :ctx)
            ON CONFLICT DO NOTHING
        """),
        {
            "inv_id": inv_id_str,
            "ev_id": evidence_id,
            "ctx": notes,
        },
    )

    return RegistrationResult(
        evidence_id=UUID(evidence_id),
        evidence_version_id=UUID(version_id),
        version_number=version_number,
        was_new_version=True,
    )

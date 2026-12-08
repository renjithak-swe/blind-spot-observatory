"""Recovery gate and disclosure reconciliation (owner item 2; M09 owns the full withdrawal ledger).

A database restored from a backup knows only the consent and withdrawal state of the moment the
backup was taken. Anything a participant withdrew afterwards would be served again. So:

- `gate_open()`: the API (middleware in main.py) and the worker (claim loop) serve only while
  bso.recovery_state says so. No row (a restore: backups exclude the table) means closed.
- `close_gate()`: run by the restore procedure after migrations.
- `export_disclosure()`: on the authoritative system, the current disclosure state of every
  contribution (status, consent records, withdrawal requests), as JSON.
- `reconcile()`: on the restored database, applies that export so the restored state is at least
  as restrictive as the authoritative one, never less: hidden statuses, newer or withdrawn consent
  and withdrawal requests are taken over; a restored contribution absent from the export (deleted
  since) is marked WITHDRAWN. Then the gate opens, recording the export's sha256 and a summary.

Without an export the gate stays closed. An old backup alone never re-opens disclosure.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime
from typing import Any

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from bso.policy import HIDDEN_FROM_OTHERS as HIDDEN

_NOT_ACTIVE = ("EXPIRED", "SUPERSEDED", "WITHDRAWN")
_CACHE_SECONDS = 5.0
_cache: tuple[float, bool] | None = None


def reset_cache() -> None:
    global _cache
    _cache = None


async def gate_open(session: AsyncSession, cached: bool = True) -> bool:
    global _cache
    now = time.monotonic()
    if cached and _cache is not None and now - _cache[0] < _CACHE_SECONDS:
        return _cache[1]
    serving = (await session.execute(text("SELECT serving FROM bso.recovery_state WHERE id = 1"))).scalar_one_or_none()
    _cache = (now, serving is True)
    return serving is True


async def close_gate(session: AsyncSession, restored_from: str, backup_taken_at: datetime) -> None:
    await session.execute(text("DELETE FROM bso.recovery_state"))
    await session.execute(
        text("""INSERT INTO bso.recovery_state (id, serving, restored_from, restored_at, backup_taken_at)
                VALUES (1, false, CAST(:src AS text), now(), CAST(:taken AS timestamptz))"""),
        {"src": restored_from, "taken": backup_taken_at})
    reset_cache()


async def export_disclosure(session: AsyncSession) -> dict[str, Any]:
    rows = (await session.execute(text("""
        SELECT c.id, c.status,
               COALESCE((SELECT jsonb_agg(to_jsonb(cr) ORDER BY cr.version_number)
                         FROM bso.consent_record cr WHERE cr.contribution_id = c.id), '[]'::jsonb) AS consents,
               COALESCE((SELECT jsonb_agg(to_jsonb(w) ORDER BY w.requested_at, w.id)
                         FROM bso.withdrawal_request w WHERE w.contribution_id = c.id), '[]'::jsonb) AS withdrawals
        FROM bso.contribution c ORDER BY c.id
    """))).all()
    exported_at = (await session.execute(text("SELECT now()"))).scalar_one()
    return {"kind": "bso-disclosure-export", "version": 1, "exported_at": exported_at.isoformat(),
            "contributions": [{"id": str(r.id), "status": r.status, "consents": r.consents,
                               "withdrawals": r.withdrawals} for r in rows]}


def export_sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


async def reconcile(session: AsyncSession, raw_export: bytes) -> dict[str, int]:
    """Apply an authoritative disclosure export to a restored database and open the gate."""
    export = json.loads(raw_export)
    if export.get("kind") != "bso-disclosure-export" or export.get("version") != 1:
        raise ValueError("not a bso disclosure export (kind/version)")
    gate = (await session.execute(text(
        "SELECT serving, backup_taken_at FROM bso.recovery_state WHERE id = 1 FOR UPDATE"))).one_or_none()
    if gate is None or gate.serving or gate.backup_taken_at is None:
        raise ValueError("no closed recovery gate with a backup time: run close-gate on the restored database first")
    if datetime.fromisoformat(export["exported_at"]) <= gate.backup_taken_at:
        raise ValueError("the export is not newer than the backup: take a fresh export from the authoritative system")
    summary = {"statuses_restricted": 0, "consents_added": 0, "consents_restricted": 0,
               "withdrawals_added": 0, "withdrawals_updated": 0, "withdrawals_kept": 0,
               "missing_from_export_withdrawn": 0,
               "only_in_export": 0}
    listed: set[str] = set()
    restored = {str(i) for i in (await session.execute(text("SELECT id FROM bso.contribution"))).scalars()}
    for c in export["contributions"]:
        cid = str(c["id"])
        listed.add(cid)
        if cid not in restored:
            summary["only_in_export"] += 1  # created after the backup: nothing restored to disclose
            continue
        if c["status"] in HIDDEN:
            # Only towards more restriction: a visible status may become any hidden one, a hidden one
            # only moves into the withdrawn family (never e.g. WITHDRAWN -> DRAFT, which is editable).
            r = await session.execute(
                text("""UPDATE bso.contribution SET status = CAST(:s AS text), updated_at = now()
                        WHERE id = CAST(:id AS uuid) AND status <> CAST(:s AS text)
                          AND (status NOT IN :hidden OR CAST(:s AS text) = 'WITHDRAWN'
                               OR (CAST(:s AS text) = 'PARTIALLY_WITHDRAWN' AND status <> 'WITHDRAWN'))""")
                .bindparams(bindparam("hidden", expanding=True)),
                {"s": c["status"], "id": cid, "hidden": list(HIDDEN)})
            summary["statuses_restricted"] += int(r.rowcount or 0)  # type: ignore[attr-defined]
        for cr in c["consents"]:
            r = await session.execute(text("""
                INSERT INTO bso.consent_record
                SELECT * FROM jsonb_populate_record(NULL::bso.consent_record, CAST(:j AS jsonb))
                ON CONFLICT (id) DO NOTHING"""), {"j": json.dumps(cr)})
            if r.rowcount:  # type: ignore[attr-defined]
                summary["consents_added"] += 1
            elif cr["status"] in _NOT_ACTIVE:
                r = await session.execute(text("""
                    UPDATE bso.consent_record SET status = CAST(:s AS text)
                    WHERE id = CAST(:id AS uuid) AND status NOT IN ('EXPIRED', 'SUPERSEDED', 'WITHDRAWN')"""),
                    {"s": cr["status"], "id": cr["id"]})
                summary["consents_restricted"] += int(r.rowcount or 0)  # type: ignore[attr-defined]
        for w in c["withdrawals"]:
            r = await session.execute(text("""
                INSERT INTO bso.withdrawal_request
                SELECT * FROM jsonb_populate_record(NULL::bso.withdrawal_request, CAST(:j AS jsonb))
                ON CONFLICT (id) DO UPDATE SET containment_status = EXCLUDED.containment_status,
                    stewardship_decision = EXCLUDED.stewardship_decision, completed_at = EXCLUDED.completed_at
                -- only a still-open restored request takes the authoritative outcome; a decided one stays
                WHERE withdrawal_request.containment_status = 'PENDING' AND withdrawal_request.stewardship_decision IS NULL
                RETURNING (xmax = 0) AS inserted"""), {"j": json.dumps(w)})
            inserted = r.scalar_one_or_none()
            summary["withdrawals_kept" if inserted is None else "withdrawals_added" if inserted
                    else "withdrawals_updated"] += 1
    for cid in restored - listed:
        await session.execute(text("""UPDATE bso.contribution SET status = 'WITHDRAWN', updated_at = now()
                                      WHERE id = CAST(:id AS uuid)"""), {"id": cid})
        summary["missing_from_export_withdrawn"] += 1
    opened = await session.execute(text("""
        UPDATE bso.recovery_state SET serving = true, reconciled_at = now(),
               reconciliation_source_sha256 = CAST(:h AS text), reconciliation_summary = CAST(:s AS jsonb)
        WHERE id = 1"""), {"h": export_sha256(raw_export), "s": json.dumps(summary)})
    if opened.rowcount != 1:  # type: ignore[attr-defined]
        raise ValueError("recovery gate row vanished during reconciliation")
    reset_cache()
    return summary

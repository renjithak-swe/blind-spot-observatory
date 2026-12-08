"""Recovery gate and disclosure reconciliation (owner item 2).

A restored database must not serve until the current disclosure and withdrawal state is applied.
The "restore" is simulated on the test DB: the authoritative state is exported, then the rows are
put back to what an older backup would hold, the gate is closed, and reconcile() runs.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

import pytest
from bso import recovery
from httpx import AsyncClient
from sqlalchemy import text

from tests.auth_helpers import db

pytestmark = pytest.mark.integration

CONSENT = {"permitted_purposes": ["research"], "permitted_audiences": ["investigation"], "consent_text_version": "v1"}


@pytest.fixture
async def gate() -> AsyncIterator[None]:
    """Leaves the shared test DB serving afterwards, whatever the test did."""
    recovery.reset_cache()
    yield
    async with db() as s:
        await s.execute(text("DELETE FROM bso.recovery_state"))
        await s.execute(text("INSERT INTO bso.recovery_state (id, serving) VALUES (1, true)"))
    recovery.reset_cache()


async def _close(reason: str = "test-restore") -> None:
    async with db() as s:
        await recovery.close_gate(s, reason)


async def _actor(c: AsyncClient) -> dict[str, str]:
    r = await c.post("/api/v1/auth/token", data={"username": f"rec-{uuid4().hex[:10]}"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def _contribution(c: AsyncClient, h: dict[str, str], inv: str) -> str:
    r = await c.post("/api/v1/contributions", headers=h, json={
        "investigation_id": inv, "contribution_type": "OBSERVATION", "epistemic_class": "SITUATED",
        "content": {"text": "synthetic"}, "consent": CONSENT})
    assert r.status_code == 201, r.text
    return str(r.json()["contribution_id"])


async def _status(cid: str) -> str:
    async with db() as s:
        return str((await s.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:i AS uuid)"),
                                    {"i": cid})).scalar_one())


@pytest.mark.parametrize("how", ["closed", "no_row"])
async def test_a_restored_database_is_not_served(client: AsyncClient, gate: None, how: str) -> None:
    if how == "closed":
        await _close()
    else:
        async with db() as s:
            await s.execute(text("DELETE FROM bso.recovery_state"))
        recovery.reset_cache()
    r = await client.get("/api/v1/investigations")
    assert r.status_code == 503 and "reconciled" in r.json()["detail"]
    assert (await client.post("/api/v1/auth/token", data={"username": "x"})).status_code == 503
    h = await client.get("/health")
    assert h.status_code == 200 and h.json()["recovery_gate"] == "closed"


async def test_reconcile_applies_later_withdrawals_and_never_loosens(client: AsyncClient, gate: None) -> None:
    h = await _actor(client)
    inv = (await client.post("/api/v1/investigations", headers=h,
                             json={"slug": f"rec-{uuid4().hex[:8]}", "title": "Recovery"})).json()["investigation_id"]
    withdrawn_later = await _contribution(client, h, inv)
    restricted_in_backup = await _contribution(client, h, inv)
    deleted_later = await _contribution(client, h, inv)
    consent_withdrawn_later = await _contribution(client, h, inv)
    before = {c: await _status(c) for c in (withdrawn_later, restricted_in_backup, consent_withdrawn_later)}

    # The authoritative system, after the backup: a withdrawal, a withdrawn consent.
    w = await client.post(f"/api/v1/contributions/{withdrawn_later}/withdrawal", headers=h,
                          json={"reason_category": "CONSENT_WITHDRAWN", "notes": "synthetic"})
    assert w.status_code == 201, w.text
    async with db() as s:
        await s.execute(text("UPDATE bso.consent_record SET status = 'WITHDRAWN' WHERE contribution_id = CAST(:i AS uuid)"),
                        {"i": consent_withdrawn_later})
        export = await recovery.export_disclosure(s)
    entries = {e["id"]: e for e in export["contributions"]}
    entries[restricted_in_backup]["status"] = before[restricted_in_backup]  # authority says visible...
    export["contributions"] = [e for e in entries.values() if e["id"] != deleted_later]  # ...and deleted one
    raw = json.dumps(export).encode()

    # The restored database: as the older backup had it.
    async with db() as s:
        await s.execute(text("DELETE FROM bso.withdrawal_request WHERE contribution_id = CAST(:i AS uuid)"),
                        {"i": withdrawn_later})
        await s.execute(text("UPDATE bso.contribution SET status = CAST(:st AS text) WHERE id = CAST(:i AS uuid)"),
                        {"i": withdrawn_later, "st": before[withdrawn_later]})
        await s.execute(text("UPDATE bso.consent_record SET status = 'ACTIVE' WHERE contribution_id = CAST(:i AS uuid)"),
                        {"i": consent_withdrawn_later})
        await s.execute(text("UPDATE bso.contribution SET status = 'RESTRICTED' WHERE id = CAST(:i AS uuid)"),
                        {"i": restricted_in_backup})
    await _close()
    assert (await client.get(f"/api/v1/contributions/{withdrawn_later}", headers=h)).status_code == 503

    async with db() as s:
        summary = await recovery.reconcile(s, raw)
    assert summary["withdrawals_added"] >= 1 and summary["consents_restricted"] >= 1
    assert summary["missing_from_export_withdrawn"] >= 1
    assert await _status(withdrawn_later) == "WITHDRAWAL_REQUESTED"
    assert await _status(restricted_in_backup) == "RESTRICTED"  # never loosened
    assert await _status(deleted_later) == "WITHDRAWN"
    async with db() as s:
        consent = (await s.execute(text("SELECT status FROM bso.consent_record WHERE contribution_id = CAST(:i AS uuid)"),
                                   {"i": consent_withdrawn_later})).scalar_one()
        state = (await s.execute(text("SELECT * FROM bso.recovery_state"))).one()
    assert consent == "WITHDRAWN"
    assert state.serving and state.reconciliation_source_sha256 == recovery.export_sha256(raw)
    assert state.restored_from == "test-restore"
    other = await _actor(client)
    r = await client.get(f"/api/v1/contributions/{withdrawn_later}", headers=other)
    assert r.status_code == 404  # served again, and the later withdrawal is honoured


async def test_reconcile_refuses_bad_input_and_open_gates(gate: None) -> None:
    async with db() as s:
        with pytest.raises(ValueError, match="gate is open"):
            await recovery.reconcile(s, json.dumps({"kind": "bso-disclosure-export", "version": 1,
                                                    "contributions": []}).encode())
    await _close()
    bad: list[dict[str, Any]] = [{"kind": "other", "version": 1}, {"kind": "bso-disclosure-export", "version": 2}]
    for export in bad:
        async with db() as s:
            with pytest.raises(ValueError, match="not a bso disclosure export"):
                await recovery.reconcile(s, json.dumps(export).encode())
    async with db() as s:
        assert not await recovery.gate_open(s, cached=False)

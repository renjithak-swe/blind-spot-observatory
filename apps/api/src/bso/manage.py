"""Operator commands. Run inside the API container or with the API's environment:

    python -m bso.manage disable-actor <actor-uuid>
    python -m bso.manage export-disclosure            > export.json   (authoritative system)
    python -m bso.manage close-gate <restored-from> <backup-taken-at ISO 8601>   (restore procedure)
    python -m bso.manage reconcile                    < export.json   (restored system)

Disabling (M01-S4) suspends the actor (refused at every request and at sign-in) and revokes all
of its sessions at once. There is no HTTP route for it: who may disable accounts is a governance
decision (M09) not yet made. The recovery commands are described in bso/recovery.py and
docs/implementation/BACKUP_RESTORE.md.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text

from bso import recovery, sessions
from bso.db.session import async_session_factory


async def disable_actor(actor_id: str | UUID) -> int:
    """Suspend the actor and revoke its sessions; returns the number of sessions revoked."""
    aid = UUID(str(actor_id))
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            found = (await s.execute(
                text("UPDATE bso.actor SET status = 'SUSPENDED' WHERE id = CAST(:a AS uuid) RETURNING id"),
                {"a": str(aid)})).scalar_one_or_none()
            if found is None:
                raise LookupError(f"no actor {aid}")
            return await sessions.revoke_all(s, aid, "ACCOUNT_DISABLED")


async def _in_tx(fn: Any) -> Any:
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            return await fn(s)


def main(argv: list[str]) -> int:
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "disable-actor" and len(args) == 1:
        revoked = asyncio.run(disable_actor(args[0]))
        print(f"actor {args[0]} suspended; {revoked} session(s) revoked")
        return 0
    if cmd == "export-disclosure" and not args:
        print(json.dumps(asyncio.run(_in_tx(recovery.export_disclosure)), sort_keys=True))
        return 0
    if cmd == "close-gate" and len(args) == 2:
        taken = datetime.fromisoformat(args[1])
        if taken.tzinfo is None:
            raise SystemExit("backup time needs a timezone")
        asyncio.run(_in_tx(lambda s: recovery.close_gate(s, args[0], taken)))
        print("recovery gate closed")
        return 0
    if cmd == "reconcile" and not args:
        raw = sys.stdin.buffer.read()
        summary = asyncio.run(_in_tx(lambda s: recovery.reconcile(s, raw)))
        print(json.dumps({"reconciled": True, "source_sha256": recovery.export_sha256(raw), **summary}))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

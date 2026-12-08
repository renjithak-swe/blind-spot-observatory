"""Operator commands (M01-S4). Run inside the API container or with the API's environment:

    python -m bso.manage disable-actor <actor-uuid>

Disabling suspends the actor (refused at every request and at sign-in) and revokes all of its
sessions at once. There is no HTTP route for it: who may disable accounts is a governance
decision (M09) not yet made.
"""

from __future__ import annotations

import asyncio
import sys
from uuid import UUID

from sqlalchemy import text

from bso import sessions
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


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "disable-actor":
        print(__doc__, file=sys.stderr)
        return 2
    revoked = asyncio.run(disable_actor(argv[1]))
    print(f"actor {argv[1]} suspended; {revoked} session(s) revoked")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

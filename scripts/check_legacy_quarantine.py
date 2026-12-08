#!/usr/bin/env python3
"""M01-S1 legacy-data migration check against the test DB at argv[2] (SQLAlchemy asyncpg URL).

  check_legacy_quarantine.py seed <url>    at revision 0019: insert pre-identity rows
  check_legacy_quarantine.py verify <url>  at head: rows unchanged, owners NULL (never
                                           auto-assigned), FKs intact, no actor invented;
                                           evidence versions scoped only when certain (0021)
Run by `make migrate-roundtrip`, which then downgrades to base (dropping the rows).
"""
import asyncio
import sys
import uuid
from datetime import UTC, datetime

import asyncpg  # type: ignore[import-untyped]
from sqlalchemy.engine import make_url

INV, CON, ANN, PRO, REV, WDR = (uuid.UUID(int=0x1E6AC0000 + i) for i in range(6))
SEED = [
    ("INSERT INTO bso.investigation (id, slug, title) VALUES ($1, 'legacy-m01-check', 'Legacy')", (INV,)),
    ("""INSERT INTO bso.contribution (id, investigation_id, contribution_type, epistemic_class, content)
        VALUES ($1, $2, 'OBSERVATION', 'SITUATED', '{"text": "legacy"}')""", (CON, INV)),
    ("""INSERT INTO bso.annotation (id, investigation_id, annotation_type, description)
        VALUES ($1, $2, 'WHOLE_DATASET', 'legacy')""", (ANN, INV)),
    ("""INSERT INTO bso.observation_proposal (id, investigation_id, question, target_variables, proposed_method)
        VALUES ($1, $2, 'legacy?', '[]', '{}')""", (PRO, INV)),
    ("""INSERT INTO bso.review (id, contribution_id, reviewer_role, outcome, rationale)
        VALUES ($1, $2, 'COMMUNITY', 'ACCEPTED', 'legacy')""", (REV, CON)),
    ("INSERT INTO bso.withdrawal_request (id, contribution_id, reason_category) VALUES ($1, $2, 'OTHER')", (WDR, CON)),
]
# 0021 backfill cases. E_ONE: evidence in one investigation. E_SHARED: two investigations, each
# version written with its own link (timestamps match one link each), plus a version matching no
# link. E_AMBIG: one transaction linked two investigations, so its version's owner is uncertain.
INV2 = uuid.UUID(int=0x1E6AC0100)
E_ONE, E_SHARED, E_AMBIG = (uuid.UUID(int=0x1E6AC0200 + i) for i in range(3))
V_ONE, V_SH1, V_SH2, V_SH_ORPHAN, V_AMBIG = (uuid.UUID(int=0x1E6AC0300 + i) for i in range(5))
T = [datetime(2026, 1, 1, 0, 0, i, tzinfo=UTC) for i in range(5)]
SEED += [("INSERT INTO bso.investigation (id, slug, title) VALUES ($1, 'legacy-m01-check-2', 'Legacy 2')", (INV2,))]
SEED += [("INSERT INTO bso.evidence (id, title, evidence_kind, epistemic_class) VALUES ($1, 'legacy', 'SOURCE_OBSERVATION', 'EMPIRICAL')", (e,))
         for e in (E_ONE, E_SHARED, E_AMBIG)]
_LINK = "INSERT INTO bso.investigation_evidence (investigation_id, evidence_id, added_at) VALUES ($1, $2, CAST($3 AS timestamptz))"
_VER = "INSERT INTO bso.evidence_version (id, evidence_id, version_number, created_at) VALUES ($1, $2, $3, CAST($4 AS timestamptz))"
SEED += [
    (_LINK, (INV, E_ONE, T[0])), (_VER, (V_ONE, E_ONE, 1, T[4])),
    (_LINK, (INV, E_SHARED, T[1])), (_VER, (V_SH1, E_SHARED, 1, T[1])),
    (_LINK, (INV2, E_SHARED, T[2])), (_VER, (V_SH2, E_SHARED, 2, T[2])),
    (_VER, (V_SH_ORPHAN, E_SHARED, 3, T[3])),
    (_LINK, (INV, E_AMBIG, T[0])), (_LINK, (INV2, E_AMBIG, T[0])), (_VER, (V_AMBIG, E_AMBIG, 1, T[0])),
]
EXPECTED_VERSION_LINKS = {(INV, V_ONE), (INV, V_SH1), (INV2, V_SH2)}  # V_SH_ORPHAN, V_AMBIG: none
# (table, id, owner column added by 0020, FK column that must still resolve)
CHECKS = [
    ("investigation", INV, "owner_actor_id", None),
    ("contribution", CON, "owner_actor_id", ("investigation_id", "investigation")),
    ("annotation", ANN, "owner_actor_id", ("investigation_id", "investigation")),
    ("observation_proposal", PRO, "owner_actor_id", ("investigation_id", "investigation")),
    ("review", REV, "reviewer_actor_id", ("contribution_id", "contribution")),
    ("withdrawal_request", WDR, "requested_by_actor_id", ("contribution_id", "contribution")),
]


async def seed(conn: asyncpg.Connection) -> list[str]:
    async with conn.transaction():
        for sql, args in SEED:
            await conn.execute(sql, *args)
    return []


async def verify(conn: asyncpg.Connection) -> list[str]:
    errors: list[str] = []
    for table, row_id, owner_col, fk in CHECKS:
        row = await conn.fetchrow(f"SELECT {owner_col} AS owner FROM bso.{table} WHERE id = $1", row_id)
        if row is None:
            errors.append(f"{table}: legacy row lost")
            continue
        if row["owner"] is not None:
            errors.append(f"{table}: {owner_col} auto-assigned ({row['owner']}); must stay NULL (quarantine)")
        if fk:
            col, parent = fk
            ok = await conn.fetchval(
                f"SELECT EXISTS (SELECT 1 FROM bso.{table} t JOIN bso.{parent} p ON p.id = t.{col} WHERE t.id = $1)", row_id
            )
            if not ok:
                errors.append(f"{table}.{col}: FK no longer resolves")
    got = {(r["investigation_id"], r["evidence_version_id"]) for r in await conn.fetch(
        "SELECT investigation_id, evidence_version_id FROM bso.investigation_evidence_version")}
    if got != EXPECTED_VERSION_LINKS:
        errors.append(f"0021 backfill: version links {sorted(map(str, got))} != expected {sorted(map(str, EXPECTED_VERSION_LINKS))}")
    if await conn.fetchval("SELECT count(*) FROM bso.actor"):
        errors.append("migration created actors; it must not invent identities")
    return errors


async def main(mode: str, url: str) -> int:
    u = make_url(url)
    conn = await asyncpg.connect(host=u.host, port=u.port, user=u.username, password=u.password, database=u.database)
    try:
        errors = await (seed(conn) if mode == "seed" else verify(conn))
    finally:
        await conn.close()
    for e in errors:
        print(f"legacy {mode}: FAIL {e}")
    if not errors:
        print(f"legacy {mode}: ok ({len(CHECKS)} tables)")
    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("seed", "verify"):
        sys.exit("usage: check_legacy_quarantine.py seed|verify <url>")
    sys.exit(asyncio.run(main(sys.argv[1], sys.argv[2])))

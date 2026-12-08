#!/usr/bin/env python3
"""Migration round-trip probes against the test DB at argv[2] (SQLAlchemy asyncpg URL).

  check_postgis.py head <url>   PostGIS installed and the bso schema has tables (after upgrade head)
  check_postgis.py base <url>   the bso schema is gone (after downgrade base)
The postgis image pre-installs the extension, so `head` alone cannot prove a migration created it;
`base` proves the downgrade really emptied the schema.
"""
import asyncio
import sys

import asyncpg  # type: ignore[import-untyped]
from sqlalchemy.engine import make_url

TABLES = "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'bso'"
SCHEMA = "SELECT count(*) FROM information_schema.schemata WHERE schema_name = 'bso'"
POSTGIS = "SELECT extversion FROM pg_extension WHERE extname = 'postgis'"


async def main(mode: str, url: str) -> int:
    u = make_url(url)
    conn = await asyncpg.connect(
        host=u.host, port=u.port, user=u.username, password=u.password, database=u.database
    )
    try:
        if mode == "base":
            n = await conn.fetchval(SCHEMA)
            print(f"db base: {'ok, bso schema dropped' if n == 0 else 'FAIL, bso schema still exists'}")
            return 0 if n == 0 else 1
        version, tables = await conn.fetchval(POSTGIS), await conn.fetchval(TABLES)
    finally:
        await conn.close()
    ok = version is not None and tables > 0
    print(f"db head: {'ok' if ok else 'FAIL'} (postgis {version}, {tables} tables in bso)")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("head", "base"):
        sys.exit("usage: check_postgis.py head|base <url>")
    sys.exit(asyncio.run(main(sys.argv[1], sys.argv[2])))

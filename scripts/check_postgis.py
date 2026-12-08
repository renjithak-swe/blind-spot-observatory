#!/usr/bin/env python3
"""Exit 0 if the PostGIS extension is installed in the database at argv[1] (SQLAlchemy asyncpg URL)."""
import asyncio
import sys

import asyncpg  # type: ignore[import-untyped]
from sqlalchemy.engine import make_url


async def main(url: str) -> int:
    u = make_url(url)
    conn = await asyncpg.connect(
        host=u.host, port=u.port, user=u.username, password=u.password, database=u.database
    )
    try:
        version = await conn.fetchval("SELECT extversion FROM pg_extension WHERE extname = 'postgis'")
    finally:
        await conn.close()
    if version is None:
        print("postgis: FAIL, extension not installed")
        return 1
    print(f"postgis: ok ({version})")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1])))

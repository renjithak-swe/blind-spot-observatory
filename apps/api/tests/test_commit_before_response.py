"""A write is committed before its response starts (found by the backup drill, 2026-12-08).

FastAPI runs request-scoped `yield` dependency exits after the response is sent, so with the
default scope a client could receive 201 and read before the transaction committed (or get 201
for a commit that then failed). httpx's ASGI transport waits for the whole app call and cannot
see this; the test calls the ASGI app directly and queries from another connection at the
moment the response starts.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import pytest
from bso.main import app
from httpx import AsyncClient
from sqlalchemy import text

from tests.auth_helpers import db

pytestmark = pytest.mark.integration


async def test_the_transaction_is_committed_when_the_response_starts(client: AsyncClient) -> None:
    token = (await client.post("/api/v1/auth/token", data={"username": f"commit-{uuid4().hex[:8]}"})).json()
    slug = f"commit-{uuid4().hex[:10]}"
    body = json.dumps({"slug": slug, "title": "Commit order"}).encode()
    seen: dict[str, Any] = {}
    sent = False

    async def receive() -> dict[str, Any]:
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        if message["type"] == "http.response.start":
            seen["status"] = message["status"]
            async with db() as s:  # a separate connection: sees only committed rows
                seen["committed"] = (await s.execute(text("SELECT count(*) FROM bso.investigation WHERE slug = :s"),
                                                     {"s": slug})).scalar_one()

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
             "scheme": "http", "path": "/api/v1/investigations", "raw_path": b"/api/v1/investigations",
             "query_string": b"", "root_path": "", "server": ("test", 80), "client": ("127.0.0.1", 1),
             "headers": [(b"host", b"test"), (b"content-type", b"application/json"),
                         (b"content-length", str(len(body)).encode()),
                         (b"authorization", f"Bearer {token['access_token']}".encode())]}
    await app(scope, receive, send)
    assert seen["status"] == 201
    assert seen["committed"] == 1

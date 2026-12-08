"""M02-S4 SSRF guard: blocked addresses, URL rules, checked redirects, connect-time pinning."""

from __future__ import annotations

import asyncio
import socket
from unittest.mock import patch

import httpx
import pytest
from bso_domain.ssrf import SsrfError, assert_safe_url, is_blocked_ip, next_hop, pinned_client


@pytest.mark.parametrize("ip", [
    "127.0.0.1", "10.0.0.1", "172.16.5.4", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0",
    "192.0.2.10", "198.51.100.1", "203.0.113.9", "224.0.0.1", "255.255.255.255", "240.0.0.1",
    "::1", "::", "fe80::1", "fc00::1", "ff02::1",
    "::ffff:10.0.0.1", "::ffff:127.0.0.1",  # IPv4-mapped
    "64:ff9b::a00:1",                       # NAT64 of 10.0.0.1
    "2002:a00:1::",                         # 6to4 of 10.0.0.1
    "2001:0:4136:e378:8000:63bf:f5ff:fffe",  # Teredo, client 10.0.0.1
    "fe80::1%eth0",
])
def test_internal_addresses_are_blocked(ip: str) -> None:
    assert is_blocked_ip(ip)


@pytest.mark.parametrize("ip", ["52.218.0.1", "8.8.8.8", "2606:4700:4700::1111", "::ffff:8.8.8.8"])
def test_global_addresses_pass(ip: str) -> None:
    assert not is_blocked_ip(ip)


def _public_dns(*_a: object, **_k: object) -> list[tuple]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("52.218.0.1", 443))]


@pytest.mark.parametrize("url", [
    "http://h.example/a.tif",              # plaintext
    "ftp://h.example/a.tif",
    "/vsicurl/https://h.example/a.tif",    # GDAL virtual path: no scheme
    "https://user:pw@h.example/a.tif",     # credentials
    "https://h.example:8443/a.tif",        # non-default port
    "https://h.example:99999/a.tif",       # invalid port
    "https://other.example/a.tif",         # not allowlisted
])
def test_url_rules(url: str) -> None:
    with patch("socket.getaddrinfo", _public_dns), pytest.raises(SsrfError):
        assert_safe_url(url, ["h.example"])


def test_allowlisted_public_url_passes() -> None:
    with patch("socket.getaddrinfo", _public_dns):
        assert_safe_url("https://h.example/a.tif", ["h.example"])


def test_redirect_hops_are_checked() -> None:
    req = httpx.Request("GET", "https://h.example/a.tif")
    with patch("socket.getaddrinfo", _public_dns):
        assert next_hop("https://h.example/a.tif", httpx.Response(200, request=req), ["h.example"]) is None
        assert next_hop("https://h.example/a.tif", httpx.Response(302, headers={"location": "/b.tif"}, request=req),
                        ["h.example"]) == "https://h.example/b.tif"
        with pytest.raises(SsrfError):  # off the allowlist
            next_hop("https://h.example/a.tif", httpx.Response(302, headers={"location": "https://evil.example/x"},
                                                                 request=req), ["h.example"])
        with pytest.raises(SsrfError):  # downgrade to http
            next_hop("https://h.example/a.tif", httpx.Response(301, headers={"location": "http://h.example/x"},
                                                                 request=req), ["h.example"])
    private = lambda *_a, **_k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 443))]  # noqa: E731
    with patch("socket.getaddrinfo", private), pytest.raises(SsrfError):  # allowlisted name, metadata IP
        next_hop("https://h.example/a.tif", httpx.Response(302, headers={"location": "/b"}, request=req), ["h.example"])


async def test_pinned_client_refuses_internal_address_at_connect() -> None:
    """The connect-time check is what stops DNS rebinding: whatever the name resolved to when
    the URL was checked, the connection itself is refused if it would reach an internal address.
    A plain client to the same local server connects (so the refusal is the guard, not the setup)."""
    hits: list[int] = []

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        hits.append(1)
        await reader.read(1024)
        writer.write(b"HTTP/1.1 200 OK\r\ncontent-length: 2\r\nconnection: close\r\n\r\nok")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        async with httpx.AsyncClient(trust_env=False) as plain:
            assert (await plain.get(f"http://localhost:{port}/")).status_code == 200
        assert hits == [1]
        async with pinned_client(5) as pinned:
            with pytest.raises(httpx.ConnectError, match="blocked IP"):
                await pinned.get(f"http://localhost:{port}/")
        assert hits == [1]  # the pinned client never reached the server
    finally:
        server.close()
        await server.wait_closed()


def test_sync_pinned_client_refuses_internal_address_at_connect() -> None:
    """The synchronous twin (M04-S3 range reads) refuses the same way; a plain client connects."""
    import http.server
    import threading

    from bso_domain.ssrf import pinned_sync_client

    hits: list[int] = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            hits.append(1)
            self.send_response(200)
            self.send_header("content-length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a: object) -> None:
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://localhost:{srv.server_address[1]}/"
    try:
        with httpx.Client(trust_env=False) as plain:
            assert plain.get(url).status_code == 200
        with pinned_sync_client(5) as pinned, pytest.raises(httpx.ConnectError, match="blocked IP"):
            pinned.get(url)
        assert hits == [1]
    finally:
        srv.shutdown()

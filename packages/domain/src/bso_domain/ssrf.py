"""SSRF guard for outbound asset fetches (API asset checks, worker COG downloads). M02-S4.

Two layers, both required:
  1. assert_safe_url: https only, no credentials, default port only, host on the provider's
     allowlist, every resolved address global (not private, loopback, link-local, metadata,
     shared, documentation, multicast or reserved, including IPv4 embedded in IPv6 forms).
  2. pinned_client: an httpx client whose connections re-resolve and re-check the address at
     connect time and then connect to that exact IP (TLS still verifies the hostname), so a DNS
     answer that changes between check and connect (rebinding) cannot reach an internal address.
     It never follows redirects: callers loop with fetch_checked, which re-checks every hop.
GDAL virtual paths (/vsicurl/, /vsis3/) have no scheme and are refused by rule 1.
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Iterable
from typing import Any
from urllib.parse import urljoin, urlparse

import httpcore
import httpx

MAX_REDIRECTS = 3


class SsrfError(Exception):
    pass


_NAT64 = ipaddress.ip_network("64:ff9b::/96")


def is_blocked_ip(addr: str) -> bool:
    """True unless the address is globally routable unicast, for IPv4 and for every IPv6 form
    that embeds an IPv4 address."""
    ip = ipaddress.ip_address(addr.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address):
        embedded = [ip.ipv4_mapped, ip.sixtofour, ip.teredo[1] if ip.teredo else None]
        if ip in _NAT64:
            embedded.append(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
        if any(e is not None and is_blocked_ip(str(e)) for e in embedded):
            return True
    return not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified


def _check_addresses(hostname: str, addresses: Iterable[str]) -> list[str]:
    found = list(addresses)
    if not found:
        raise SsrfError(f"DNS returned no addresses for {hostname!r}")
    for ip in found:
        if is_blocked_ip(ip):
            raise SsrfError(f"Host {hostname!r} resolved to a blocked IP address: {ip}")
    return found


def assert_safe_url(url: str, allowed_hosts: list[str]) -> None:
    """Raise SsrfError unless `url` may be fetched. allowed_hosts: the provider's asset_hosts."""
    if any(ord(c) <= 0x20 or ord(c) == 0x7F for c in url):  # urlparse silently strips some of these
        raise SsrfError("URL contains whitespace or control characters")
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise SsrfError(f"Only https is fetched; scheme {parsed.scheme!r} rejected")
    if parsed.username is not None or parsed.password is not None:
        raise SsrfError("URLs with credentials are rejected")
    hostname = parsed.hostname
    if not hostname:
        raise SsrfError("URL has no hostname")
    try:
        port = parsed.port
    except ValueError as exc:
        raise SsrfError(f"Invalid port: {exc}") from exc
    if port not in (None, 443):
        raise SsrfError(f"Port {port} rejected; only the default https port is fetched")
    if not allowed_hosts:
        raise SsrfError("No asset_hosts configured for this provider — all outbound fetches are blocked")
    if hostname not in allowed_hosts:
        raise SsrfError(f"Host {hostname!r} is not in the configured asset_hosts allowlist")
    try:
        results = socket.getaddrinfo(hostname, 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise SsrfError(f"DNS resolution failed for {hostname!r}: {exc}") from exc
    _check_addresses(hostname, (str(r[4][0]) for r in results))


class PinnedBackend(httpcore.AsyncNetworkBackend):
    """Resolve, check and connect to the checked IP in one step (no rebinding window)."""

    def __init__(self) -> None:
        self._inner = httpcore.AnyIOBackend()

    async def connect_tcp(self, host: str, port: int, timeout: float | None = None,
                          local_address: str | None = None, socket_options: Any = None) -> httpcore.AsyncNetworkStream:
        import asyncio

        try:
            infos = await asyncio.get_running_loop().getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
        except socket.gaierror as exc:
            raise httpcore.ConnectError(f"DNS resolution failed for {host!r}: {exc}") from exc
        try:
            addresses = _check_addresses(host, (str(i[4][0]) for i in infos))
        except SsrfError as exc:
            raise httpcore.ConnectError(str(exc)) from exc
        last: Exception | None = None
        for address in dict.fromkeys(addresses):  # every address passed the check; try each in turn
            try:
                return await self._inner.connect_tcp(address, port, timeout=timeout,
                                                     local_address=local_address, socket_options=socket_options)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                last = exc
        raise httpcore.ConnectError(f"could not connect to {host!r}: {last}")

    async def connect_unix_socket(self, *args: Any, **kwargs: Any) -> httpcore.AsyncNetworkStream:
        raise httpcore.ConnectError("unix sockets are never used for outbound fetches")

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


def pinned_client(timeout: float) -> httpx.AsyncClient:
    transport = httpx.AsyncHTTPTransport()
    # httpx exposes no network_backend option; swap in a pool that uses the pinned backend.
    # apps/api/tests/test_m02_ssrf.py (pinned client test) proves this still takes effect if httpx internals change.
    transport._pool = httpcore.AsyncConnectionPool(
        ssl_context=httpx.create_ssl_context(), network_backend=PinnedBackend())
    return httpx.AsyncClient(transport=transport, follow_redirects=False, timeout=timeout, trust_env=False)


class SyncPinnedBackend(httpcore.NetworkBackend):
    """Synchronous twin of PinnedBackend, for readers GDAL calls synchronously (M04-S3 range reads)."""

    def __init__(self) -> None:
        self._inner = httpcore.SyncBackend()

    def connect_tcp(self, host: str, port: int, timeout: float | None = None,
                    local_address: str | None = None, socket_options: Any = None) -> httpcore.NetworkStream:
        try:
            infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
        except socket.gaierror as exc:
            raise httpcore.ConnectError(f"DNS resolution failed for {host!r}: {exc}") from exc
        try:
            addresses = _check_addresses(host, (str(i[4][0]) for i in infos))
        except SsrfError as exc:
            raise httpcore.ConnectError(str(exc)) from exc
        last: Exception | None = None
        for address in dict.fromkeys(addresses):
            try:
                return self._inner.connect_tcp(address, port, timeout=timeout,
                                               local_address=local_address, socket_options=socket_options)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                last = exc
        raise httpcore.ConnectError(f"could not connect to {host!r}: {last}")

    def connect_unix_socket(self, *args: Any, **kwargs: Any) -> httpcore.NetworkStream:
        raise httpcore.ConnectError("unix sockets are never used for outbound fetches")

    def sleep(self, seconds: float) -> None:
        self._inner.sleep(seconds)


def pinned_sync_client(timeout: float) -> httpx.Client:
    transport = httpx.HTTPTransport()
    transport._pool = httpcore.ConnectionPool(  # same swap as pinned_client
        ssl_context=httpx.create_ssl_context(), network_backend=SyncPinnedBackend())
    return httpx.Client(transport=transport, follow_redirects=False, timeout=timeout, trust_env=False)


def next_hop(current_url: str, response: httpx.Response, allowed_hosts: list[str]) -> str | None:
    """The redirect target if `response` is a redirect (checked like the first URL), else None."""
    if not response.is_redirect:
        return None
    location = response.headers.get("location", "")
    if not location:
        raise SsrfError("Redirect without a Location header")
    target: str = urljoin(current_url, str(location))
    assert_safe_url(target, allowed_hosts)
    return target

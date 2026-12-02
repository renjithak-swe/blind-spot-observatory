"""SSRF guard for outbound asset fetches.

Shared between the API (asset-access verification) and the worker (COG download).

shortcut: DNS-rebind TOCTOU not mitigated (IP could change between check and connect);
          upgrade to pinned-IP approach (httpx transport with pre-resolved address) for production.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


class SsrfError(Exception):
    pass


_BLOCKED_NETWORKS = [
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),    # link-local + EC2/GCP metadata
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("240.0.0.0/4"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("::ffff:0:0/96"),
]


def _is_private(addr: str) -> bool:
    ip = ipaddress.ip_address(addr)
    return any(ip in net for net in _BLOCKED_NETWORKS)


def assert_safe_url(url: str, allowed_hosts: list[str]) -> None:
    """Raise SsrfError if the URL targets a private IP or an un-configured host.

    allowed_hosts: provider.asset_hosts list from ProvidersConfig.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise SsrfError(f"Non-http(s) scheme rejected: {parsed.scheme!r}")

    hostname = parsed.hostname
    if not hostname:
        raise SsrfError("URL has no hostname")

    if not allowed_hosts:
        raise SsrfError("No asset_hosts configured for this provider — all outbound fetches are blocked")
    if hostname not in allowed_hosts:
        raise SsrfError(f"Host {hostname!r} is not in the configured asset_hosts allowlist")

    try:
        results = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise SsrfError(f"DNS resolution failed for {hostname!r}: {exc}") from exc

    for _fam, _type, _proto, _canon, sockaddr in results:
        ip = sockaddr[0]
        if _is_private(ip):
            raise SsrfError(f"Host {hostname!r} resolved to a blocked IP address: {ip}")

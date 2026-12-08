"""OIDC relying party for the backend-for-frontend (M01-S4; A19, Auth0 initial provider D-F-1).

Authorization Code flow with PKCE (S256), state and nonce, confidential client. Token checks use
PyJWT (signature, alg allowlist, iss, aud, exp, iat, nonce); keys come from the issuer's JWKS,
cached and refetched when an unknown `kid` appears (key rotation).

Only the provider's configured issuer is contacted: the discovery document, the JWKS and the
token endpoint must be https on the issuer's own host. No provider token is kept: the ID token
is verified once at the callback and the BFF issues its own session (bso/sessions.py).
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode, urlsplit

import httpx
import jwt

from bso.config import settings

ALGORITHMS = ["RS256"]  # Auth0's default signing algorithm; HS256/none are never accepted
SCOPES = "openid"  # minimum: authentication only, no profile, email or provider API access
LEEWAY_SECONDS = 60
_META_TTL = 3600.0
_JWKS_MIN_REFETCH = 60.0  # an unknown kid refetches at most once a minute
_FAILURE_TTL = 30.0  # a failed fetch is not retried for this long (outage, hostile load)

# Replaced in tests by an httpx.MockTransport serving a synthetic issuer.
transport: httpx.AsyncBaseTransport | None = None


class OidcError(Exception):
    """Login failed. `code` is a fixed, non-sensitive reason shown to the user."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Identity:
    issuer: str
    subject: str


@dataclass
class _Cache:
    meta: dict[str, Any] | None = None
    meta_at: float = 0.0
    keys: dict[str, jwt.PyJWK] | None = None
    keys_at: float = 0.0
    failed_at: float = -1e9
    lock: asyncio.Lock | None = None


_cache = _Cache()


def reset_cache() -> None:
    global _cache
    _cache = _Cache()


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=transport, timeout=10.0, follow_redirects=False)


def _same_issuer_host(url: object) -> str:
    issuer = urlsplit(settings.oidc_issuer)
    if not isinstance(url, str):
        raise OidcError("provider_misconfigured")
    u = urlsplit(url)
    if u.scheme != "https" or u.netloc != issuer.netloc:
        raise OidcError("provider_misconfigured")
    return url


def _lock() -> asyncio.Lock:
    if _cache.lock is None:
        _cache.lock = asyncio.Lock()
    return _cache.lock


def _recently_failed() -> bool:
    return time.monotonic() - _cache.failed_at < _FAILURE_TTL


async def _metadata() -> dict[str, Any]:
    if _cache.meta is not None and time.monotonic() - _cache.meta_at < _META_TTL:
        return _cache.meta
    async with _lock():  # one fetch at a time; waiters reuse its result
        if _cache.meta is not None and time.monotonic() - _cache.meta_at < _META_TTL:
            return _cache.meta
        if _recently_failed():
            raise OidcError("provider_unavailable")
        try:
            return await _fetch_metadata()
        except OidcError:
            _cache.failed_at = time.monotonic()
            raise


async def _fetch_metadata() -> dict[str, Any]:
    url = settings.oidc_issuer.rstrip("/") + "/.well-known/openid-configuration"
    try:
        async with _client() as c:
            r = await c.get(url)
        r.raise_for_status()
        meta = r.json()
    except (httpx.HTTPError, ValueError):
        raise OidcError("provider_unavailable") from None
    if not isinstance(meta, dict) or meta.get("issuer") != settings.oidc_issuer:
        raise OidcError("provider_misconfigured")
    for key in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
        _same_issuer_host(meta.get(key))
    if "end_session_endpoint" in meta:
        _same_issuer_host(meta["end_session_endpoint"])
    _cache.meta, _cache.meta_at = meta, time.monotonic()
    return meta


async def _fetch_keys(meta: dict[str, Any]) -> dict[str, jwt.PyJWK]:
    try:
        async with _client() as c:
            r = await c.get(meta["jwks_uri"])
        r.raise_for_status()
        jwks = jwt.PyJWKSet.from_dict(r.json())
    except (httpx.HTTPError, ValueError, jwt.PyJWTError):
        raise OidcError("provider_unavailable") from None
    keys = {k.key_id: k for k in jwks.keys if k.key_id and getattr(k, "public_key_use", None) in (None, "sig")}
    _cache.keys, _cache.keys_at = keys, time.monotonic()
    return keys


async def _signing_key(token: str) -> jwt.PyJWK:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise OidcError("invalid_token") from None
    kid = header.get("kid")
    if header.get("alg") not in ALGORITHMS or not isinstance(kid, str):
        raise OidcError("invalid_token")
    keys = _cache.keys
    stale = keys is None or time.monotonic() - _cache.keys_at > _META_TTL
    rotate = keys is not None and kid not in keys and time.monotonic() - _cache.keys_at >= _JWKS_MIN_REFETCH
    if stale or rotate:  # rotation: the issuer may have published a new key
        meta = await _metadata()
        async with _lock():
            if _cache.keys is keys:  # nobody refreshed while we waited
                if _recently_failed():
                    raise OidcError("provider_unavailable")
                try:
                    await _fetch_keys(meta)
                except OidcError:
                    _cache.failed_at = time.monotonic()
                    raise
            keys = _cache.keys
    if keys is None or kid not in keys:
        raise OidcError("invalid_token")
    return keys[kid]


async def _decode(token: str, audience: str, require: list[str]) -> dict[str, Any]:
    key = await _signing_key(token)
    try:
        claims: dict[str, Any] = jwt.decode(
            token, key, algorithms=ALGORITHMS, audience=audience, issuer=settings.oidc_issuer,
            leeway=LEEWAY_SECONDS, options={"require": ["exp", "iat", "iss", "aud", "sub", *require]},
        )
    except jwt.PyJWTError:
        raise OidcError("invalid_token") from None
    sub = claims.get("sub")
    if not isinstance(sub, str) or not 1 <= len(sub) <= 255:
        raise OidcError("invalid_token")
    return claims


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def redirect_uri() -> str:
    return settings.public_base_url + "/api/v1/auth/callback"


@dataclass(frozen=True)
class LoginStart:
    url: str
    state: str
    nonce: str
    code_verifier: str


async def start_login() -> LoginStart:
    meta = await _metadata()
    state, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    query = urlencode({
        "response_type": "code",
        "client_id": settings.oidc_client_id,
        "redirect_uri": redirect_uri(),
        "scope": SCOPES,
        "state": state,
        "nonce": nonce,
        "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()),
        "code_challenge_method": "S256",
    })
    return LoginStart(f"{meta['authorization_endpoint']}?{query}", state, nonce, verifier)


async def finish_login(code: str, nonce: str, code_verifier: str) -> Identity:
    """Exchange the code (with the PKCE verifier and the client secret) and verify the ID token."""
    meta = await _metadata()
    try:
        async with _client() as c:
            r = await c.post(meta["token_endpoint"], data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri(),
                "code_verifier": code_verifier,
                "client_id": settings.oidc_client_id,
                "client_secret": settings.oidc_client_secret,
            })
        body = r.json() if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        raise OidcError("provider_unavailable") from None
    id_token = body.get("id_token") if isinstance(body, dict) else None
    if not isinstance(id_token, str):
        raise OidcError("code_exchange_failed")
    claims = await _decode(id_token, settings.oidc_client_id, ["nonce"])
    if not secrets.compare_digest(str(claims["nonce"]), nonce):
        raise OidcError("invalid_token")
    aud = claims["aud"]
    multi = isinstance(aud, list) and len(aud) > 1
    if (multi or "azp" in claims) and claims.get("azp") != settings.oidc_client_id:
        raise OidcError("invalid_token")
    return Identity(settings.oidc_issuer, claims["sub"])


async def verify_access_token(token: str) -> Identity:
    """A Bearer access token for OIDC_API_AUDIENCE. An ID token (aud = client id) is refused."""
    if not (settings.oidc_enabled and settings.oidc_api_audience):
        raise OidcError("invalid_token")
    claims = await _decode(token, settings.oidc_api_audience, [])
    return Identity(settings.oidc_issuer, claims["sub"])


async def logout_url() -> str | None:
    """RP-initiated logout at the provider, returning to the app; None if it offers none."""
    try:
        meta = await _metadata()
    except OidcError:
        return None
    end = meta.get("end_session_endpoint")
    if not isinstance(end, str):
        return None
    return f"{end}?{urlencode({'client_id': settings.oidc_client_id, 'post_logout_redirect_uri': settings.public_base_url + '/'})}"

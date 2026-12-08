"""M01-S4: OIDC backend-for-frontend against a synthetic issuer (no Auth0 tenant needed).

The issuer is an httpx.MockTransport serving discovery, JWKS and a token endpoint that signs
ID tokens with test RSA keys. Every claim the BFF checks is varied here: signature, alg, iss, aud,
exp, nonce, state binding, PKCE, key rotation; plus sessions, CSRF, logout, expiry, account
disabling, identity mapping and the ID-token/access-token separation.
"""

from __future__ import annotations

import base64
import hashlib
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
import jwt
import pytest
from bso import oidc, sessions
from bso.config import settings
from bso.main import app
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from tests.auth_helpers import db

pytestmark = pytest.mark.integration

ISSUER = "https://issuer.test/"
CLIENT_ID = "bso-web-client"
API_AUD = "https://api.bso.test"
APP = "https://app.test"


def _key(kid: str) -> tuple[Any, dict[str, Any]]:
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(priv.public_key(), as_dict=True)
    jwk.update({"kid": kid, "use": "sig", "alg": "RS256"})
    return priv, jwk


_K1 = _key("k1")
_K2 = _key("k2")


@dataclass
class Issuer:
    published: list[dict[str, Any]] = field(default_factory=lambda: [_K1[1]])
    claims: dict[str, Any] = field(default_factory=dict)  # overrides for the next ID token
    sign_with: Any = None
    kid: str = "k1"
    header: dict[str, Any] = field(default_factory=dict)
    raw_token: str | None = None
    token_endpoint: str = ISSUER + "oauth/token"
    authorize: dict[str, str] = field(default_factory=dict)
    exchanges: list[dict[str, str]] = field(default_factory=list)
    jwks_fetches: int = 0
    discovery_fetches: int = 0
    down: bool = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == ISSUER + ".well-known/openid-configuration":
            self.discovery_fetches += 1
            if self.down:
                return httpx.Response(503)
            return httpx.Response(200, json={
                "issuer": ISSUER, "authorization_endpoint": ISSUER + "authorize",
                "token_endpoint": self.token_endpoint, "jwks_uri": ISSUER + ".well-known/jwks.json",
                "end_session_endpoint": ISSUER + "oidc/logout"})
        if url == ISSUER + ".well-known/jwks.json":
            self.jwks_fetches += 1
            return httpx.Response(200, json={"keys": self.published})
        if url == ISSUER + "oauth/token" and request.method == "POST":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            self.exchanges.append(form)
            return httpx.Response(200, json={"id_token": self.raw_token or self.id_token(), "access_token": "opaque"})
        return httpx.Response(404)

    def id_token(self, **extra: Any) -> str:
        now = int(time.time())
        body = {"iss": ISSUER, "aud": CLIENT_ID, "sub": "google-oauth2|alice", "iat": now, "exp": now + 300,
                "nonce": self.authorize.get("nonce", "")}
        body.update(self.claims)
        body.update(extra)
        body = {k: v for k, v in body.items() if v is not None}
        return jwt.encode(body, self.sign_with or _K1[0], algorithm="RS256", headers={"kid": self.kid, **self.header})


@pytest.fixture
def issuer(monkeypatch: pytest.MonkeyPatch) -> Issuer:
    iss = Issuer()
    monkeypatch.setattr(settings, "oidc_issuer", ISSUER)
    monkeypatch.setattr(settings, "oidc_client_id", CLIENT_ID)
    monkeypatch.setattr(settings, "oidc_client_secret", "synthetic-secret")
    monkeypatch.setattr(settings, "oidc_api_audience", API_AUD)
    monkeypatch.setattr(settings, "public_base_url", APP)
    monkeypatch.setattr(settings, "session_cookie_secure", True)
    monkeypatch.setattr(oidc, "transport", httpx.MockTransport(iss.handler))
    oidc.reset_cache()
    yield iss
    oidc.reset_cache()


@pytest.fixture
async def browser() -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=APP) as c:
        yield c


async def _start(c: AsyncClient, iss: Issuer, return_to: str = "/investigations") -> str:
    r = await c.get("/api/v1/auth/login", params={"return_to": return_to})
    assert r.status_code == 302, r.text
    loc = urlsplit(r.headers["location"])
    assert f"{loc.scheme}://{loc.netloc}/" == ISSUER
    iss.authorize = {k: v[0] for k, v in parse_qs(loc.query).items()}
    return iss.authorize["state"]


async def _login(c: AsyncClient, issuer: Issuer, return_to: str = "/investigations", **claims: Any) -> httpx.Response:
    iss = issuer
    state = await _start(c, iss, return_to)
    iss.claims = claims
    return await c.get("/api/v1/auth/callback", params={"code": "code-1", "state": state})


def _error(r: httpx.Response) -> str | None:
    q = parse_qs(urlsplit(r.headers.get("location", "")).query)
    return q.get("auth_error", [None])[0]


async def _csrf(c: AsyncClient) -> str:
    r = await c.get("/api/v1/auth/session")
    assert r.json()["authenticated"], r.text
    return str(r.json()["csrf_token"])


def _sub() -> str:
    return f"google-oauth2|{uuid4().hex}"


async def test_login_flow_pkce_state_nonce_and_session(issuer: Issuer, browser: AsyncClient) -> None:
    r = await _login(browser, issuer, sub=_sub())
    assert r.status_code == 303 and r.headers["location"] == "/investigations", r.text
    a = issuer.authorize
    assert a["scope"] == "openid" and a["response_type"] == "code" and a["client_id"] == CLIENT_ID
    assert a["redirect_uri"] == APP + "/api/v1/auth/callback" and a["code_challenge_method"] == "S256"
    sent = issuer.exchanges[-1]
    assert sent["client_secret"] == "synthetic-secret" and sent["redirect_uri"] == a["redirect_uri"]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(sent["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    assert challenge == a["code_challenge"]
    cookie = r.headers.get_list("set-cookie")
    session_cookie = next(h for h in cookie if h.startswith("__Host-bso_session="))
    for attr in ("HttpOnly", "Secure", "Path=/", "SameSite=lax"):
        assert attr.lower() in session_cookie.lower(), session_cookie
    assert "access_token" not in r.text and "opaque" not in str(r.headers)  # no provider token leaves
    info = (await browser.get("/api/v1/auth/session")).json()
    assert info["authenticated"] and info["actor"]["display_name"] == "Participant"


async def test_writes_need_the_csrf_header_and_same_origin(issuer: Issuer, browser: AsyncClient) -> None:
    await _login(browser, issuer, sub=_sub())
    body = {"slug": f"oidc-{uuid4().hex[:8]}", "title": "Cookie write"}
    assert (await browser.post("/api/v1/investigations", json=body)).status_code == 403
    assert (await browser.post("/api/v1/investigations", json=body, headers={"X-CSRF-Token": "x" * 64})).status_code == 403
    token = await _csrf(browser)
    evil = {"X-CSRF-Token": token, "Origin": "https://evil.test"}
    assert (await browser.post("/api/v1/investigations", json=body, headers=evil)).status_code == 403
    r = await browser.post("/api/v1/investigations", json=body, headers={"X-CSRF-Token": token, "Origin": APP})
    assert r.status_code == 201, r.text
    assert (await browser.get("/api/v1/investigations")).status_code == 200  # reads need no token


@pytest.mark.parametrize("tamper", ["no_cookie", "other_state", "replay"])
async def test_state_is_bound_to_the_browser_and_single_use(issuer: Issuer, browser: AsyncClient, tamper: str) -> None:
    state = await _start(browser, issuer)
    issuer.claims = {"sub": _sub()}
    if tamper == "no_cookie":
        browser.cookies.clear()
    if tamper == "other_state":
        state = state[:-2] + "xx"
    if tamper == "replay":
        ok = await browser.get("/api/v1/auth/callback", params={"code": "c", "state": state})
        assert _error(ok) is None
        browser.cookies.set(sessions.login_cookie_name(), state, domain="app.test")
    r = await browser.get("/api/v1/auth/callback", params={"code": "c", "state": state})
    assert _error(r) == "login_expired"
    if tamper != "replay":
        assert not (await browser.get("/api/v1/auth/session")).json()["authenticated"]


async def test_a_state_from_another_browser_is_refused(issuer: Issuer, browser: AsyncClient) -> None:
    """Login CSRF: the attacker starts a login and sends the victim its callback URL."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url=APP) as attacker:
        attacker_state = await _start(attacker, issuer)
    await _start(browser, issuer)  # the victim has its own login cookie
    issuer.claims = {"sub": _sub()}
    r = await browser.get("/api/v1/auth/callback", params={"code": "c", "state": attacker_state})
    assert _error(r) == "login_expired"
    assert not (await browser.get("/api/v1/auth/session")).json()["authenticated"]


@pytest.mark.parametrize("bad", [
    {"nonce": "not-the-nonce"},
    {"iss": "https://evil.test/"},
    {"aud": "another-client"},
    {"aud": [CLIENT_ID, "x"], "azp": "x"},
    {"azp": "another-client"},
    {"exp": int(time.time()) - 3600},
    {"iat": None},
    {"nonce": None},
    {"sub": ""},
    {"sub": "x" * 300},
])
async def test_id_token_claims_are_enforced(issuer: Issuer, browser: AsyncClient, bad: dict[str, Any]) -> None:
    r = await _login(browser, issuer, **{"sub": _sub(), **bad})
    assert _error(r) == "invalid_token", r.headers
    assert not (await browser.get("/api/v1/auth/session")).json()["authenticated"]


async def test_signature_and_algorithm_are_enforced(issuer: Issuer, browser: AsyncClient) -> None:
    issuer.sign_with = _K2[0]  # right kid, wrong key
    assert _error(await _login(browser, issuer, sub=_sub())) == "invalid_token"
    issuer.sign_with = None
    now = int(time.time())
    for token in (
        jwt.encode({"iss": ISSUER, "aud": CLIENT_ID, "sub": "x", "iat": now, "exp": now + 60}, "s" * 32,
                   algorithm="HS256", headers={"kid": "k1"}),
        jwt.encode({"iss": ISSUER, "aud": CLIENT_ID, "sub": "x", "iat": now, "exp": now + 60}, None,
                   algorithm="none", headers={"kid": "k1"}),
    ):
        issuer.raw_token = token
        assert _error(await _login(browser, issuer)) == "invalid_token"


async def test_key_rotation_refetches_the_jwks(issuer: Issuer, browser: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _error(await _login(browser, issuer, sub=_sub())) is None
    fetches = issuer.jwks_fetches
    issuer.published = [_K1[1], _K2[1]]
    issuer.kid, issuer.sign_with = "k2", _K2[0]
    monkeypatch.setattr(oidc, "_JWKS_MIN_REFETCH", 0.0)
    assert _error(await _login(browser, issuer, sub=_sub())) is None
    assert issuer.jwks_fetches == fetches + 1
    issuer.kid = "k9"  # unknown even after a refetch
    assert _error(await _login(browser, issuer, sub=_sub())) == "invalid_token"


async def test_discovery_endpoints_must_stay_on_the_issuer(issuer: Issuer, browser: AsyncClient) -> None:
    issuer.token_endpoint = "https://evil.test/oauth/token"
    r = await browser.get("/api/v1/auth/login")
    assert _error(r) == "provider_misconfigured"


async def test_identity_is_issuer_and_subject_never_email_or_claimed_roles(issuer: Issuer, browser: AsyncClient) -> None:
    tag = uuid4().hex
    common = {"email": f"same-{tag}@example.org", "email_verified": True, "roles": ["STEWARD"],
              "https://bso/roles": ["STEWARD"], "name": "Real Name"}
    ids = []
    for sub in (f"google-oauth2|{tag}", f"github|{tag}", f"google-oauth2|{tag}"):
        browser.cookies.clear()
        await _login(browser, issuer, sub=sub, **common)
        info = (await browser.get("/api/v1/auth/session")).json()
        ids.append(info["actor"]["id"])
        assert info["actor"]["display_name"] == "Participant"  # no name or e-mail copied
        r = await browser.patch(f"/api/v1/withdrawals/{uuid4()}", json={"decision": "APPROVED"},
                                headers={"X-CSRF-Token": info["csrf_token"]})
        assert r.status_code == 403 and r.json()["detail"] == "Steward role required"  # not from claims
    assert ids[0] != ids[1] and ids[0] == ids[2]  # same e-mail, separate accounts; same sub, same actor


async def test_session_rotation_logout_and_provider_logout(issuer: Issuer, browser: AsyncClient) -> None:
    await _login(browser, issuer, sub=_sub())
    first = browser.cookies.get(sessions.cookie_name())
    await _login(browser, issuer, sub=_sub())
    second = browser.cookies.get(sessions.cookie_name())
    assert first and second and first != second
    async with AsyncClient(transport=ASGITransport(app=app), base_url=APP) as other:
        other.cookies.set(sessions.cookie_name(), first, domain="app.test")
        assert (await other.get("/api/v1/auth/session")).json()["authenticated"] is False  # rotated out
    assert (await browser.post("/api/v1/auth/logout")).status_code == 403  # CSRF
    r = await browser.post("/api/v1/auth/logout", headers={"X-CSRF-Token": await _csrf(browser)})
    assert r.status_code == 200 and r.json()["logout_url"].startswith(ISSUER + "oidc/logout?")
    assert "post_logout_redirect_uri=https%3A%2F%2Fapp.test%2F" in r.json()["logout_url"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url=APP) as other:
        other.cookies.set(sessions.cookie_name(), second, domain="app.test")
        assert (await other.get("/api/v1/auth/session")).json()["authenticated"] is False  # revoked
        assert (await other.post("/api/v1/investigations", json={}, headers={"X-CSRF-Token": sessions.csrf_token(second)})).status_code == 401


@pytest.mark.parametrize("column", ["expires_at", "last_seen_at"])
async def test_expired_and_idle_sessions_are_refused(issuer: Issuer, browser: AsyncClient, column: str) -> None:
    await _login(browser, issuer, sub=_sub())
    value = browser.cookies.get(sessions.cookie_name())
    async with db() as s:
        await s.execute(text(f"UPDATE bso.auth_session SET {column} = now() - interval '1 day' WHERE token_hash = :h"),
                        {"h": sessions.digest(value)})
    assert (await browser.get("/api/v1/auth/session")).json()["authenticated"] is False
    r = await browser.post("/api/v1/investigations", json={}, headers={"X-CSRF-Token": sessions.csrf_token(value)})
    assert r.status_code == 401


async def test_disabled_accounts_cannot_sign_in_or_keep_sessions(issuer: Issuer, browser: AsyncClient) -> None:
    from bso.manage import disable_actor

    sub = _sub()
    await _login(browser, issuer, sub=sub)
    actor_id = (await browser.get("/api/v1/auth/session")).json()["actor"]["id"]
    value = browser.cookies.get(sessions.cookie_name())
    assert await disable_actor(actor_id) >= 1
    r = await browser.post("/api/v1/investigations", json={}, headers={"X-CSRF-Token": sessions.csrf_token(value)})
    assert r.status_code == 401
    browser.cookies.clear()
    assert _error(await _login(browser, issuer, sub=sub)) == "account_disabled"


async def test_id_tokens_are_never_bearer_credentials(issuer: Issuer, browser: AsyncClient) -> None:
    sub = _sub()
    await _login(browser, issuer, sub=sub)  # the actor exists
    await _start(browser, issuer)
    id_token = issuer.id_token(sub=sub)
    r = await browser.get("/api/v1/investigations", headers={"Authorization": f"Bearer {id_token}"})
    assert r.status_code == 401
    now = int(time.time())
    access = jwt.encode({"iss": ISSUER, "aud": [API_AUD, ISSUER + "userinfo"], "sub": sub, "iat": now, "exp": now + 60},
                        _K1[0], algorithm="RS256", headers={"kid": "k1"})
    async with AsyncClient(transport=ASGITransport(app=app), base_url=APP) as api:
        assert (await api.get("/api/v1/investigations", headers={"Authorization": f"Bearer {access}"})).status_code == 200


async def test_provider_errors_are_not_echoed(issuer: Issuer, browser: AsyncClient) -> None:
    state = await _start(browser, issuer)
    r = await browser.get("/api/v1/auth/callback", params={"state": state, "error": "access_denied",
                                                            "error_description": "<script>x</script>"})
    assert _error(r) == "login_cancelled" and "script" not in r.headers["location"]


@pytest.mark.parametrize("value", [
    None, "", "https://evil.test/", "//evil.test", "/\\evil.test", "\\\\evil", "javascript:alert(1)",
    "/ok\r\nSet-Cookie: x", "/api/v1/auth/login", "/" + "a" * 600, "evil.test",
])
def test_return_to_only_allows_local_paths(value: str | None) -> None:
    assert sessions.safe_return_to(value) == "/"


def test_return_to_keeps_local_paths() -> None:
    assert sessions.safe_return_to("/investigations/abc?tab=evidence#x") == "/investigations/abc?tab=evidence#x"


async def test_login_is_404_when_oidc_is_off(client: AsyncClient) -> None:
    assert not settings.oidc_enabled
    assert (await client.get("/api/v1/auth/login")).status_code == 404
    assert (await client.get("/api/v1/auth/callback")).status_code == 404
    info = (await client.get("/api/v1/auth/session")).json()
    assert info == {"authenticated": False, "methods": {"oidc": False, "dev": True}}


async def test_dev_session_cookie_signs_in_the_web_app(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "public_base_url", APP)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=APP) as c:
        r = await c.post("/api/v1/auth/dev-session", data={"username": f"dev-{uuid4().hex[:8]}"})
        assert r.status_code == 200 and "access_token" not in r.text
        token = await _csrf(c)
        r = await c.post("/api/v1/investigations", json={"slug": f"dev-{uuid4().hex[:8]}", "title": "t"},
                         headers={"X-CSRF-Token": token})
        assert r.status_code == 201, r.text


async def test_login_cookie_and_answers_are_not_stored(issuer: Issuer, browser: AsyncClient) -> None:
    r = await browser.get("/api/v1/auth/login")
    login_cookie = next(h for h in r.headers.get_list("set-cookie") if h.startswith("__Host-bso_login="))
    for attr in ("HttpOnly", "Secure", "Path=/", "SameSite=lax", "Max-Age=600"):
        assert attr.lower() in login_cookie.lower(), login_cookie
    assert "domain=" not in login_cookie.lower()
    assert r.headers["cache-control"] == "private, no-store"


async def test_api_answers_are_private_and_vary_on_cookie(issuer: Issuer, browser: AsyncClient) -> None:
    """Review M1: a shared cache must never keep a cookie-authenticated answer."""
    await _login(browser, issuer, sub=_sub())
    r = await browser.get("/api/v1/investigations")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "private, no-store" and "Cookie" in r.headers["vary"]


async def test_non_ascii_tokens_are_refused_not_errors(issuer: Issuer, browser: AsyncClient) -> None:
    browser.cookies.set(sessions.cookie_name(), "garbage", domain="app.test")
    r = await browser.post("/api/v1/investigations", json={}, headers={"X-CSRF-Token": "\u00e9".encode()})
    assert r.status_code == 403
    browser.cookies.set(sessions.login_cookie_name(), "abc", domain="app.test")
    r = await browser.get("/api/v1/auth/callback", params={"state": "\u00e9", "code": "c"})
    assert _error(r) == "login_expired"


@pytest.mark.parametrize("cookie", ["garbage", "revoked"])
async def test_a_stale_cookie_reads_as_a_guest(issuer: Issuer, browser: AsyncClient, cookie: str) -> None:
    """Review minor 3: guests keep exploring (and tiles keep loading) with an old cookie."""
    if cookie == "revoked":
        await _login(browser, issuer, sub=_sub())
        await browser.post("/api/v1/auth/logout", headers={"X-CSRF-Token": await _csrf(browser)})
    browser.cookies.set(sessions.cookie_name(), "stale-" + uuid4().hex, domain="app.test")
    assert (await browser.get("/api/v1/investigations")).status_code == 200
    assert (await browser.post("/api/v1/investigations", json={"slug": "x", "title": "x"},
                               headers={"X-CSRF-Token": "x"})).status_code == 403


async def test_unknown_keys_refetch_at_most_once_a_minute(issuer: Issuer, browser: AsyncClient) -> None:
    await _login(browser, issuer, sub=_sub())
    fetches = issuer.jwks_fetches
    issuer.kid = "k9"
    for _ in range(3):
        assert _error(await _login(browser, issuer, sub=_sub())) == "invalid_token"
    assert issuer.jwks_fetches == fetches  # keys fetched under a minute ago: no refetch per request


async def test_provider_outage_is_not_hammered(issuer: Issuer, browser: AsyncClient) -> None:
    issuer.down = True
    for _ in range(5):
        assert _error(await browser.get("/api/v1/auth/login")) == "provider_unavailable"
    assert issuer.discovery_fetches == 1  # failures are cached for a while


async def test_dev_session_refuses_cross_site_posts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "public_base_url", APP)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=APP) as c:
        r = await c.post("/api/v1/auth/dev-session", data={"username": "victim"}, headers={"Origin": "https://evil.test"})
        assert r.status_code == 403 and sessions.cookie_name() not in r.headers.get("set-cookie", "")

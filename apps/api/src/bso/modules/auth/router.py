"""Auth API: the OIDC backend-for-frontend (M01-S4) and dev/test sign-in.

GET  /api/v1/auth/login?return_to=/path  302 to the provider (Auth0 Universal Login); 404 if OIDC is off
GET  /api/v1/auth/callback               provider returns here; sets the session cookie, 302 to return_to
GET  /api/v1/auth/session                who is signed in, the CSRF token, which sign-in methods exist
POST /api/v1/auth/logout                 revokes the session; answers the provider logout URL
POST /api/v1/auth/dev-session            dev/test only: username -> session cookie (the web app's dev sign-in)
POST /api/v1/auth/token                  dev/test only: username -> Bearer token (API tests and scripts)
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, Form, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from bso import admission, handoff, oidc, sessions
from bso.auth import DEV_ISSUER, dev_auth_allowed, dev_login, dev_session, oidc_actor
from bso.config import settings
from bso.db.session import async_session_factory

router = APIRouter(tags=["auth"])
log = logging.getLogger(__name__)

_login_limit = admission.peer_rate_limit(
    "oidc-login", lambda: admission.Limit(settings.login_per_minute, settings.login_per_minute))
# The callback has its own bucket: it already needs a valid single-use state, and sharing one with
# /login halved the sign-ins every user behind one proxy address could make.
_callback_limit = admission.peer_rate_limit(
    "oidc-callback", lambda: admission.Limit(settings.login_per_minute * 3, settings.login_per_minute * 3))
_dev_limit = admission.peer_rate_limit(
    "dev-login", lambda: admission.Limit(settings.dev_login_per_minute, settings.dev_login_per_minute))


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _fail(code: str, request: Request | None = None) -> RedirectResponse:
    """Back to the app with a fixed reason code; never the provider's own error text."""
    # The sign-in controls live in the investigations layout, so the reason is shown there; a guest
    # with an area waiting goes back to the handoff page to sign in again or discard it (M03-S2).
    page = "/handoff" if request is not None and handoff.token_of(request) else "/investigations"
    r = RedirectResponse(page + "?" + urlencode({"auth_error": code}), status_code=303)
    sessions.clear_cookie(r, sessions.login_cookie_name())
    _no_store(r)
    return r


@router.get("/api/v1/auth/login", dependencies=[_login_limit])
async def login(request: Request, return_to: str | None = None, handoff_area: bool = False) -> RedirectResponse:
    if not settings.oidc_enabled:
        raise HTTPException(status_code=404, detail="Not Found")
    try:
        start = await oidc.start_login()
    except oidc.OidcError as e:
        return _fail(e.code)
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            await sessions.save_login(s, start.state, start.nonce, start.code_verifier,
                                      "/handoff" if handoff_area else sessions.safe_return_to(return_to))
            await handoff.mark_login(s, handoff.token_of(request), start.state, from_handoff=handoff_area)
    r = RedirectResponse(start.url, status_code=302)
    # Binds the login to this browser: the callback must carry the same state in this cookie.
    sessions.set_cookie(r, sessions.login_cookie_name(), start.state, sessions.LOGIN_MAX_AGE)
    _no_store(r)
    return r


@router.get("/api/v1/auth/callback", dependencies=[_callback_limit])
async def callback(request: Request, state: str | None = None, code: str | None = None,
                   error: str | None = None) -> RedirectResponse:
    if not settings.oidc_enabled:
        raise HTTPException(status_code=404, detail="Not Found")
    bound = request.cookies.get(sessions.login_cookie_name())
    if not state or not bound or len(state) > 128 or not sessions.same(bound, state):
        return _fail("login_expired")
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            pending = await sessions.take_login(s, state)  # consumed even if what follows fails
    if pending is None:
        return _fail("login_expired", request)
    if error is not None or not code or len(code) > 2048:
        return _fail("login_cancelled" if error == "access_denied" else "login_failed", request)
    nonce, verifier, return_to = pending
    try:
        identity = await oidc.finish_login(code, nonce, verifier)
    except oidc.OidcError as e:
        log.warning("oidc login failed: %s", e.code)
        return _fail(e.code)
    previous = request.cookies.get(sessions.cookie_name())
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            actor_id = await oidc_actor(s, identity)
            if actor_id is None:
                return _fail("account_disabled")
            if previous:  # rotation: the pre-login session (if any) ends here
                await sessions.revoke(s, previous, "ROTATED")
            value = await sessions.create(s, actor_id, identity.issuer)
            await handoff.signed_in(s, handoff.token_of(request), actor_id, state=state, from_handoff=False)
    r = RedirectResponse(return_to, status_code=303)
    sessions.clear_cookie(r, sessions.login_cookie_name())
    sessions.set_cookie(r, sessions.cookie_name(), value, settings.session_absolute_hours * 3600)
    _no_store(r)
    return r


@router.get("/api/v1/auth/session")
async def session_info(request: Request, response: Response) -> dict[str, Any]:
    _no_store(response)
    methods = {"oidc": settings.oidc_enabled, "dev": dev_auth_allowed()}
    value = request.cookies.get(sessions.cookie_name())
    found = None
    if value:
        async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
            async with s.begin():
                found = await sessions.lookup(s, value)
    if value is None or found is None:
        if value is not None:
            sessions.clear_cookie(response, sessions.cookie_name())
        return {"authenticated": False, "methods": methods}
    return {"authenticated": True, "methods": methods, "csrf_token": sessions.csrf_token(value),
            "actor": {"id": str(found[0]), "display_name": found[1]}}


@router.post("/api/v1/auth/logout")
async def logout(request: Request, response: Response) -> dict[str, str | None]:
    _no_store(response)
    value = request.cookies.get(sessions.cookie_name())
    if value is None:
        return {"logout_url": None}
    # CSRF: otherwise any site could sign a participant out.
    if not sessions.csrf_ok(value, request.headers.get(sessions.CSRF_HEADER)):
        raise HTTPException(status_code=403, detail="CSRF check failed")
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            await sessions.revoke(s, value, "LOGOUT")
            await handoff.discard(s, handoff.token_of(request))  # shared device: nothing left behind
    sessions.clear_cookie(response, sessions.cookie_name())
    handoff.clear_cookie(response)
    return {"logout_url": await oidc.logout_url() if settings.oidc_enabled else None}


@router.post("/api/v1/auth/dev-session", dependencies=[_dev_limit])
async def dev_sign_in(request: Request, response: Response, username: str = Form(..., max_length=64),
                      handoff_area: bool = Form(False)) -> dict[str, str]:
    if not handoff.same_origin(request):  # Origin and Fetch metadata, so a missing Origin header is not a bypass
        raise HTTPException(status_code=403, detail="Origin check failed")  # dev login CSRF
    value = await dev_session(username, request.cookies.get(sessions.cookie_name()))
    async with async_session_factory() as s:  # noqa: SIM117 (CLAUDE.md session pattern)
        async with s.begin():
            found = await sessions.lookup(s, value)
            if found is not None:  # dev seam: "started from the handoff" is the page's own flag
                await handoff.signed_in(s, handoff.token_of(request), found[0], state=None,
                                        from_handoff=handoff_area)
    sessions.set_cookie(response, sessions.cookie_name(), value, settings.session_absolute_hours * 3600)
    _no_store(response)
    return {"issuer": DEV_ISSUER}


# Each new dev username provisions an actor row: throttle per peer (M02-S3).
@router.post("/api/v1/auth/token", dependencies=[_dev_limit])
async def get_token(username: str = Form(..., max_length=64)) -> dict[str, str]:
    return await dev_login(username)

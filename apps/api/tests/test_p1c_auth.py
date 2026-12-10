"""P1-C auth tests.

Covers: token endpoint, 401/403 enforcement, role boundaries, routes sweep.
"""

from __future__ import annotations

from datetime import UTC

import pytest
from fastapi.testclient import TestClient


class TestAuthEndpoints:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        with TestClient(app) as client:
            self.client = client
            yield

    def test_dev_login_returns_token_without_authority_claims(self):
        import jwt
        resp = self.client.post("/api/v1/auth/token", data={"username": "alice"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["token_type"] == "bearer"
        claims = jwt.decode(body["access_token"], options={"verify_signature": False})
        assert claims["iss"] == "bso-dev" and claims["sub"] == "alice" and claims["aud"] == "bso-api"
        assert "role" not in claims  # authority comes from the database, never the token

    def test_password_field_is_not_a_credential(self):
        # No passwords exist (A09); an extra form field changes nothing.
        resp = self.client.post("/api/v1/auth/token", data={"username": "steward", "password": "steward123"})
        assert resp.status_code == 200

    @pytest.mark.parametrize("name", ["", "Alice", "a" * 65, "../x", "a b", "-lead"])
    def test_dev_login_rejects_malformed_usernames(self, name):
        resp = self.client.post("/api/v1/auth/token", data={"username": name})
        assert resp.status_code == 422

    def test_dev_login_is_404_when_disabled(self, monkeypatch):
        from bso.config import settings
        monkeypatch.setattr(settings, "dev_auth_enabled", False)
        assert self.client.post("/api/v1/auth/token", data={"username": "alice"}).status_code == 404

    def test_dev_tokens_rejected_when_dev_auth_disabled(self, monkeypatch):
        from bso.config import settings
        token = self.client.post("/api/v1/auth/token", data={"username": "alice"}).json()["access_token"]
        monkeypatch.setattr(settings, "dev_auth_enabled", False)
        resp = self.client.post("/api/v1/investigations", json={"title": "t", "question": "q"},
                                headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 401

    def test_role_claim_in_token_is_ignored(self):
        import jwt
        from bso.auth import DEV_ISSUER, issue_token
        from bso.config import settings
        self.client.post("/api/v1/auth/token", data={"username": "mallory"})
        forged = jwt.decode(issue_token(DEV_ISSUER, "mallory"), options={"verify_signature": False})
        forged["role"] = "STEWARD"
        token = jwt.encode(forged, settings.jwt_secret, algorithm="HS256")
        from uuid import uuid4
        resp = self.client.patch(f"/api/v1/withdrawals/{uuid4()}", json={"decision": "APPROVED"},
                                 headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 403

    @pytest.mark.parametrize("claims", [
        {"iss": "https://evil.example", "aud": "bso-api"},
        {"iss": "bso-dev", "aud": "other-api"},
        {"iss": "bso-dev"},
    ])
    def test_wrong_issuer_or_audience_returns_401(self, claims):
        from datetime import datetime, timedelta

        import jwt
        from bso.config import settings
        self.client.post("/api/v1/auth/token", data={"username": "alice"})
        payload = {"sub": "alice", "exp": datetime.now(UTC) + timedelta(minutes=5), **claims}
        token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
        resp = self.client.post("/api/v1/investigations", json={"title": "t", "question": "q"},
                                headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 401

    def test_valid_token_for_unprovisioned_identity_returns_401(self):
        from bso.auth import DEV_ISSUER, issue_token
        token = issue_token(DEV_ISSUER, "never-logged-in")
        resp = self.client.post("/api/v1/investigations", json={"title": "t", "question": "q"},
                                headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 401

    def test_no_token_on_write_endpoint_returns_401(self):
        from uuid import uuid4
        resp = self.client.post(
            "/api/v1/contributions",
            json={
                "investigation_id": str(uuid4()),
                "contribution_type": "OBSERVATION",
                "epistemic_class": "EMPIRICAL",
                "title": "t",
                "description": "d",
                "consent_given": True,
                "consent_scope": "s",
            },
        )
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == "Bearer"

    def test_tampered_token_returns_401(self):
        from uuid import uuid4
        resp = self.client.post(
            "/api/v1/contributions",
            json={"investigation_id": str(uuid4()), "contribution_type": "OBSERVATION",
                  "epistemic_class": "EMPIRICAL", "title": "t", "description": "d",
                  "consent_given": True, "consent_scope": "s"},
            headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.bad.sig"},
        )
        assert resp.status_code == 401

    def test_review_of_unknown_contribution_is_404_not_403(self):
        from uuid import uuid4

        from tests.auth_helpers import dev_token
        token = dev_token(self.client, "contributor")
        resp = self.client.post(
            f"/api/v1/contributions/{uuid4()}/reviews",
            json={"outcome": "ACCEPTED", "rationale": "ok"},
            headers={"Authorization": f"Bearer {token}"},
        )
        # Reviews need an assignment (M01-S3), not a role; an unseen id answers like a missing one.
        assert resp.status_code == 404

    def test_discovery_search_requires_no_auth(self):
        """POST /discovery/search is intentionally open (read-only semantics)."""
        resp = self.client.post(
            "/api/v1/discovery/search",
            json={
                "provider": "nonexistent",
                "collection": "test",
                "aoi": {"type": "Point", "coordinates": [0, 0]},
                "datetime": {"start": "2023-01-01T00:00:00Z", "end": "2023-12-31T00:00:00Z"},
            },
        )
        assert resp.status_code != 401

    def test_all_write_routes_require_auth(self):
        """Sweep every write-method route via OpenAPI spec (authoritative path list)."""
        from bso.main import app

        # discovery/search is intentionally open (read-only semantics, no data mutation)
        # Sign-in endpoints (no actor yet) and logout (acts on the caller's own cookie only).
        exempted = {"/api/v1/auth/token", "/api/v1/auth/dev-session", "/api/v1/auth/logout",
                    "/api/v1/discovery/search", "/api/v1/discovery/passport",  # live read, nothing stored
                    "/api/v1/places/search",
                    "/api/v1/aoi/validate",
                    "/api/v1/coverage",  # stateless, rate limited
                    "/api/v1/scene-views",  # stateless public picture, rate limited
                    "/api/v1/terrain/summary",  # stateless read of a fixed public DEM, rate limited
                    "/api/v1/handoff"}  # M03-S2: guest draft by cookie; same-origin checked  # M03-S1: read-only place lookup, rate limited
        failures: list[str] = []
        checked = 0

        openapi_paths = app.openapi()["paths"]
        for path, path_item in openapi_paths.items():
            write_methods = {
                m.upper() for m in path_item
                if m.upper() not in {"GET", "HEAD", "OPTIONS"} and not m.startswith("x-")
            }
            if not write_methods or path in exempted:
                continue
            url = (
                path
                .replace("{investigation_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{contribution_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{limitation_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{proposal_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{assessment_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{disagreement_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{withdrawal_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{experiment_id}", "00000000-0000-0000-0000-000000000000")
                .replace("{claim_id}", "00000000-0000-0000-0000-000000000000")
            )
            for method in sorted(write_methods):
                resp = self.client.request(method, url)
                checked += 1
                if resp.status_code != 401:
                    failures.append(f"{method} {path} → {resp.status_code} (expected 401)")

        assert checked >= 22, f"Sweep checked only {checked} routes — route discovery broken"
        assert not failures, "Unprotected write routes:\n" + "\n".join(failures)


@pytest.mark.integration
async def test_suspended_actor_token_returns_401():
    """Account lifecycle: a token stops working the moment the actor is not ACTIVE."""
    from bso.main import app
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import text

    from tests.auth_helpers import db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        token = (await c.post("/api/v1/auth/token", data={"username": "suspend-me"})).json()["access_token"]
        h = {"Authorization": f"Bearer {token}"}
        body = {"title": "t", "question": "q"}
        assert (await c.post("/api/v1/investigations", json=body, headers=h)).status_code != 401
        async with db() as s:
            await s.execute(text("""UPDATE bso.actor SET status = 'SUSPENDED' WHERE id =
                (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'suspend-me')"""))
        try:
            assert (await c.post("/api/v1/investigations", json=body, headers=h)).status_code == 401
        finally:
            async with db() as s:
                await s.execute(text("""UPDATE bso.actor SET status = 'ACTIVE' WHERE id =
                    (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'suspend-me')"""))


@pytest.mark.parametrize("env", [
    {"bso_env": "production", "dev_auth_enabled": True},
    {"bso_env": "production", "dev_stewards": "root"},
    {"bso_env": "production", "jwt_secret": "change-me-before-any-real-deployment-32-chars-min"},
    {"bso_env": "development", "jwt_secret": "short"},
])
def test_settings_fail_closed(env):
    from bso.config import Settings
    from pydantic import ValidationError
    kwargs = {"jwt_secret": "x" * 40, "_env_file": None, **env}
    with pytest.raises(ValidationError):
        Settings(**kwargs)


def test_production_settings_accept_strong_secret_without_dev_identity():
    from bso.config import Settings
    s = Settings(**_PROD_OK, _env_file=None)
    assert s.bso_env == "production"


# A production configuration with nothing left at its development default.
_PROD_OK = {
    "bso_env": "production", "jwt_secret": "p" * 48, "dev_auth_enabled": False, "dev_stewards": "",
    "database_url": "postgresql+asyncpg://app@db.internal:5432/bso", "debug": False,
    "object_storage_access_key": "prod-key", "object_storage_secret_key": "prod-secret-value",
    "public_base_url": "https://bso.example", "session_cookie_secure": True,
}


@pytest.mark.parametrize("base", ["https://bso.example/", "https://bso.example/app", "https://bso.example:443",
                                  "https://user@bso.example", "ftp://bso.example", "bso.example"])
def test_public_base_url_must_be_a_bare_origin(base):
    """Review minor 10: anything else never equals the browser's Origin header."""
    from bso.config import Settings
    with pytest.raises(ValueError):
        Settings(**{**_PROD_OK, "public_base_url": base}, _env_file=None)


@pytest.mark.parametrize("override", [
    {"database_url": "postgresql+asyncpg://bso:bso_dev@db:5432/bso"},
    {"database_url": "postgresql+asyncpg://app@localhost:5432/bso"},
    {"database_url": "postgresql+asyncpg://bso:<password>@db:5432/bso"},  # prod.env.example placeholder
    {"object_storage_access_key": "bso_dev"},
    {"object_storage_secret_key": "bso_dev_secret"},
    {"debug": True},
    {"session_cookie_secure": False},  # M01-S4: session cookies only over https in production
    {"public_base_url": "http://bso.example"},
])
def test_production_refuses_development_defaults(override):
    from bso.config import Settings
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Settings(**{**_PROD_OK, **override}, _env_file=None)


def test_docs_and_schema_are_off_in_production(monkeypatch):
    import importlib

    import bso.config
    import bso.main
    monkeypatch.setattr(bso.config.settings, "bso_env", "production")
    prod = importlib.reload(bso.main)
    try:
        assert prod.app.openapi_url is None and prod.app.docs_url is None and prod.app.redoc_url is None
    finally:
        monkeypatch.undo()
        importlib.reload(bso.main)


@pytest.mark.integration
async def test_created_investigation_records_its_owner():
    """Ownership comes from the authenticated actor, never from the request body."""
    from uuid import uuid4

    from bso.main import app
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import text

    from tests.auth_helpers import db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        token = (await c.post("/api/v1/auth/token", data={"username": "owner-a"})).json()["access_token"]
        r = await c.post("/api/v1/investigations",
                         json={"slug": f"own-{uuid4().hex[:8]}", "title": "t", "owner_actor_id": str(uuid4())},
                         headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 201, r.text
    async with db() as s:
        owner = (await s.execute(text("""
            SELECT i.subject FROM bso.investigation v JOIN bso.actor_identity i ON i.actor_id = v.owner_actor_id
            WHERE v.id = CAST(:id AS uuid)"""), {"id": r.json()["investigation_id"]})).scalar_one()
    assert owner == "owner-a"


def test_settings_require_explicit_environment(monkeypatch):
    from bso.config import Settings
    from pydantic import ValidationError
    monkeypatch.delenv("BSO_ENV", raising=False)
    with pytest.raises(ValidationError):
        Settings(jwt_secret="x" * 40, _env_file=None)


@pytest.mark.integration
async def test_revoked_dev_steward_grant_is_not_recreated_on_login():
    from uuid import uuid4

    from bso.main import app
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import text

    from tests.auth_helpers import db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        await c.post("/api/v1/auth/token", data={"username": "steward"})
        async with db() as s:
            await s.execute(text("""UPDATE bso.role_grant SET revoked_at = now() WHERE revoked_at IS NULL AND actor_id =
                (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'steward')"""))
        try:
            token = (await c.post("/api/v1/auth/token", data={"username": "steward"})).json()["access_token"]
            r = await c.patch(f"/api/v1/withdrawals/{uuid4()}", json={"decision": "APPROVED"},
                              headers={"Authorization": f"Bearer {token}"})
            assert r.status_code == 403
        finally:
            async with db() as s:  # restore for other tests: a fresh grant row
                await s.execute(text("""INSERT INTO bso.role_grant (actor_id, role)
                    SELECT actor_id, 'STEWARD' FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'steward'"""))

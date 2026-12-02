"""P1-C auth tests.

Covers: token endpoint, 401/403 enforcement, role boundaries, routes sweep.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


class TestAuthEndpoints:
    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        with TestClient(app) as client:
            self.client = client
            yield

    def test_valid_steward_credentials_return_token(self):
        resp = self.client.post(
            "/api/v1/auth/token",
            data={"username": "steward", "password": "steward123"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "access_token" in body
        assert body["token_type"] == "bearer"

    def test_valid_contributor_credentials_return_token(self):
        resp = self.client.post(
            "/api/v1/auth/token",
            data={"username": "contributor", "password": "contributor123"},
        )
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    def test_wrong_password_returns_401(self):
        resp = self.client.post(
            "/api/v1/auth/token",
            data={"username": "steward", "password": "wrong"},
        )
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == "Bearer"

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

    def test_contributor_cannot_submit_review_steward_route(self):
        from bso.auth import create_token
        from uuid import uuid4
        token = create_token("contributor", "CONTRIBUTOR")
        resp = self.client.post(
            f"/api/v1/contributions/{uuid4()}/reviews",
            json={"reviewer_role": "COMMUNITY", "outcome": "ACCEPTED", "rationale": "ok"},
            headers={"Authorization": f"Bearer {token}"},
        )
        # Steward-only route: CONTRIBUTOR gets 403
        assert resp.status_code == 403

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
        exempted = {"/api/v1/auth/token", "/api/v1/discovery/search"}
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

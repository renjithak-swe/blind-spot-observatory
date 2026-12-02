"""E02 catalogue module tests.

Fast tests (no live network): normalization, SSRF guard, asset mock, pagination bound.
Live tests: pytest marker 'live', excluded from CI.
"""

from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from bso.modules.catalogue.domain import (
    AssetAvailability,
    MetadataStatus,
    SearchCriteria,
    SearchPage,
)
from bso.modules.catalogue.providers import CollectionConfig, ProvidersConfig, ProviderConfig
from bso.modules.catalogue.ssrf import SsrfError, assert_safe_url
from bso.modules.catalogue.stac_adapter import _normalize_item

FIXTURES = Path(__file__).parent / "fixtures" / "stac"
BELLANDUR_AOI = {
    "type": "Polygon",
    "coordinates": [
        [[77.636, 12.908], [77.726, 12.908], [77.726, 12.978], [77.636, 12.978], [77.636, 12.908]]
    ],
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_item(name: str) -> dict[str, Any]:
    with (FIXTURES / name).open() as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Normalization tests
# ---------------------------------------------------------------------------

class TestNormalization:
    def test_copernicus_item_normalized(self) -> None:
        item_dict = _load_item("copernicus_item.json")
        c = _normalize_item(item_dict, "copernicus", "sentinel2_l2a", "sentinel-2-l2a", BELLANDUR_AOI)

        assert c.provider_id == "copernicus"
        assert c.collection_id == "sentinel2_l2a"
        assert c.stac_collection_id == "sentinel-2-l2a"
        assert c.provider_item_id == item_dict["id"]
        assert c.acquired_at != ""
        assert c.platform.status == MetadataStatus.REPORTED
        assert c.platform.value is not None
        assert c.scene_cloud_cover.status == MetadataStatus.REPORTED
        assert c.intersects_aoi.status == MetadataStatus.DERIVED
        assert len(c.assets) > 0
        # raw_item must be the original dict, not pystac re-serialization
        assert c.raw_item is item_dict
        assert "properties" in c.raw_item

    def test_earth_search_item_normalized(self) -> None:
        item_dict = _load_item("earth_search_item.json")
        c = _normalize_item(item_dict, "earth_search", "sentinel2_l2a_collection1", "sentinel-2-c1-l2a", BELLANDUR_AOI)

        assert c.stac_collection_id == "sentinel-2-c1-l2a"
        assert c.scene_cloud_cover.status == MetadataStatus.REPORTED

    def test_missing_cloud_cover_becomes_unknown_not_zero(self) -> None:
        item_dict = _load_item("item_missing_props.json")
        c = _normalize_item(item_dict, "earth_search", "sentinel2_l2a_collection1", "sentinel-2-c1-l2a")

        assert c.scene_cloud_cover.status == MetadataStatus.UNKNOWN
        assert c.scene_cloud_cover.value is None

    def test_missing_projection_props_does_not_raise(self) -> None:
        item_dict = _load_item("item_missing_props.json")
        _normalize_item(item_dict, "earth_search", "sentinel2_l2a_collection1", "sentinel-2-c1-l2a")

    def test_no_aoi_gives_not_checked(self) -> None:
        item_dict = _load_item("copernicus_item.json")
        c = _normalize_item(item_dict, "copernicus", "sentinel2_l2a", "sentinel-2-l2a", aoi=None)
        assert c.intersects_aoi.status == MetadataStatus.NOT_CHECKED

    def test_provider_metadata_preserved(self) -> None:
        item_dict = _load_item("copernicus_item.json")
        c = _normalize_item(item_dict, "copernicus", "sentinel2_l2a", "sentinel-2-l2a")
        assert c.provider_metadata == item_dict["properties"]

    def test_unsupported_media_asset_is_retained(self) -> None:
        item_dict = _load_item("item_unsupported_media.json")
        c = _normalize_item(item_dict, "copernicus", "sentinel2_l2a", "sentinel-2-l2a")
        keys = [a.key for a in c.assets]
        assert "weird_asset" in keys
        weird = next(a for a in c.assets if a.key == "weird_asset")
        assert weird.media_type == "application/x-hdf5"


# ---------------------------------------------------------------------------
# Provider config tests
# ---------------------------------------------------------------------------

class TestProviderConfig:
    def _make_config(self) -> ProvidersConfig:
        return ProvidersConfig(
            providers={
                "copernicus": ProviderConfig(
                    endpoint="https://stac.opensearch.dataspace.copernicus.eu/v1",
                    enabled=True,
                    asset_hosts=["zipper.dataspace.copernicus.eu"],
                    collections={
                        "sentinel2_l2a": CollectionConfig(
                            id="sentinel-2-l2a", product_family="sentinel-2-l2a"
                        )
                    },
                )
            }
        )

    def test_known_provider_returns_config(self) -> None:
        cfg = self._make_config()
        p = cfg.get("copernicus")
        assert p.endpoint == "https://stac.opensearch.dataspace.copernicus.eu/v1"

    def test_unknown_provider_raises(self) -> None:
        cfg = self._make_config()
        with pytest.raises(ValueError, match="Unknown provider"):
            cfg.get("nonexistent")

    def test_disabled_provider_raises(self) -> None:
        cfg = ProvidersConfig(
            providers={
                "disabled": ProviderConfig(
                    endpoint="https://example.com",
                    enabled=False,
                    collections={},
                )
            }
        )
        with pytest.raises(ValueError, match="disabled"):
            cfg.get("disabled")

    def test_unknown_collection_key_raises(self) -> None:
        cfg = self._make_config()
        p = cfg.get("copernicus")
        with pytest.raises(ValueError, match="Unknown collection key"):
            p.collection("landsat_c2")

    def test_non_https_endpoint_rejected(self) -> None:
        with pytest.raises(ValueError, match="https"):
            ProviderConfig(endpoint="http://example.com", collections={})

    def test_providers_toml_loads(self) -> None:
        from bso.config import settings
        from bso.modules.catalogue.providers import load_providers
        cfg = load_providers(settings.providers_config_path)
        assert "copernicus" in cfg.providers
        assert "earth_search" in cfg.providers
        cop = cfg.get("copernicus")
        assert cop.endpoint.startswith("https://")
        col = cop.collection("sentinel2_l2a")
        assert col.id == "sentinel-2-l2a"


# ---------------------------------------------------------------------------
# SSRF guard tests
# ---------------------------------------------------------------------------

class TestSsrfGuard:
    def test_private_ip_rejected(self) -> None:
        with patch("socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [
                (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("10.0.0.1", 0))
            ]
            with pytest.raises(SsrfError, match="blocked IP"):
                # Host is in allowlist so it passes that check; blocked at IP stage
                assert_safe_url("https://internal.example.com/data.tif", ["internal.example.com"])

    def test_loopback_rejected(self) -> None:
        with patch("socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [
                (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("127.0.0.1", 0))
            ]
            with pytest.raises(SsrfError, match="blocked IP"):
                assert_safe_url("https://localhost/data.tif", ["localhost"])

    def test_link_local_rejected(self) -> None:
        with patch("socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [
                (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("169.254.169.254", 0))
            ]
            with pytest.raises(SsrfError, match="blocked IP"):
                assert_safe_url("https://metadata.internal/latest", ["metadata.internal"])

    def test_empty_allowlist_rejects_all(self) -> None:
        with pytest.raises(SsrfError, match="No asset_hosts"):
            assert_safe_url("https://example.com/data.tif", [])

    def test_host_not_in_allowlist_rejected(self) -> None:
        with patch("socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [
                (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("1.2.3.4", 0))
            ]
            with pytest.raises(SsrfError, match="allowlist"):
                assert_safe_url(
                    "https://evil.example.com/data.tif",
                    allowed_hosts=["trusted.example.com"],
                )

    def test_non_https_scheme_rejected(self) -> None:
        with pytest.raises(SsrfError, match="scheme"):
            assert_safe_url("ftp://example.com/file.tif", [])

    def test_allowed_host_with_public_ip_passes(self) -> None:
        with patch("socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [
                (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("52.218.0.1", 0))
            ]
            # Should not raise
            assert_safe_url(
                "https://trusted.example.com/data.tif",
                allowed_hosts=["trusted.example.com"],
            )

    @pytest.mark.asyncio
    async def test_redirect_to_unlisted_host_returns_blocked(self) -> None:
        from unittest.mock import AsyncMock, MagicMock
        import httpx
        from bso.modules.catalogue.asset_check import check_asset_access

        # First hop redirects to an unlisted host
        redirect_resp = MagicMock(spec=httpx.Response)
        redirect_resp.status_code = 302
        redirect_resp.is_redirect = True
        redirect_resp.is_success = False
        redirect_resp.headers = {"location": "https://evil.example.com/file.tif"}

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = False
        mock_client.head.return_value = redirect_resp

        with patch("bso.modules.catalogue.asset_check.httpx.AsyncClient", return_value=mock_client):
            result = await check_asset_access(
                href="https://trusted.host/data.tif",
                provider_id="earth_search",
                collection_id="sentinel2_l2a_collection1",
                item_id="test-item",
                asset_key="red",
                allowed_hosts=["trusted.host"],  # evil.example.com not listed
                timeout=10,
            )

        assert result.availability == AssetAvailability.BLOCKED


# ---------------------------------------------------------------------------
# Asset check tests
# ---------------------------------------------------------------------------

class TestAssetCheck:
    def _make_mock_client(self, response: "httpx.Response | None" = None, side_effect: "Any" = None) -> "Any":
        """Return an AsyncMock httpx client that acts as an async context manager."""
        from unittest.mock import AsyncMock, MagicMock
        import httpx

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = False
        if side_effect is not None:
            mock_client.head.side_effect = side_effect
        elif response is not None:
            mock_client.head.return_value = response
        return mock_client

    def _make_response(self, status_code: int) -> "Any":
        from unittest.mock import MagicMock
        import httpx
        resp = MagicMock(spec=httpx.Response)
        resp.status_code = status_code
        resp.is_redirect = False
        resp.is_success = 200 <= status_code < 300
        return resp

    @pytest.mark.asyncio
    async def test_available_asset(self) -> None:
        from bso.modules.catalogue.asset_check import check_asset_access
        import httpx

        mock_client = self._make_mock_client(response=self._make_response(200))

        with patch("bso.modules.catalogue.asset_check.assert_safe_url"):
            with patch("bso.modules.catalogue.asset_check.httpx.AsyncClient", return_value=mock_client):
                result = await check_asset_access(
                    href="https://trusted.host/data.tif",
                    provider_id="earth_search",
                    collection_id="sentinel2_l2a_collection1",
                    item_id="test-item",
                    asset_key="red",
                    allowed_hosts=["trusted.host"],
                    timeout=10,
                )

        assert result.availability == AssetAvailability.AVAILABLE

    @pytest.mark.asyncio
    async def test_s3_scheme_returns_not_http_scheme(self) -> None:
        from bso.modules.catalogue.asset_check import check_asset_access

        result = await check_asset_access(
            href="s3://bucket/path/file.jp2",
            provider_id="copernicus",
            collection_id="sentinel2_l2a",
            item_id="test-item",
            asset_key="B02_10m",
            allowed_hosts=["zipper.dataspace.copernicus.eu"],
            timeout=10,
        )
        assert result.availability == AssetAvailability.NOT_HTTP_SCHEME

    @pytest.mark.asyncio
    async def test_timeout_returns_timeout_status(self) -> None:
        from bso.modules.catalogue.asset_check import check_asset_access
        import httpx

        mock_client = self._make_mock_client(side_effect=httpx.TimeoutException("timed out"))

        with patch("bso.modules.catalogue.asset_check.assert_safe_url"):
            with patch("bso.modules.catalogue.asset_check.httpx.AsyncClient", return_value=mock_client):
                result = await check_asset_access(
                    href="https://trusted.host/data.tif",
                    provider_id="earth_search",
                    collection_id="sentinel2_l2a_collection1",
                    item_id="test-item",
                    asset_key="red",
                    allowed_hosts=["trusted.host"],
                    timeout=1,
                )

        assert result.availability == AssetAvailability.TIMEOUT

    @pytest.mark.asyncio
    async def test_auth_required_distinguished_from_missing(self) -> None:
        from bso.modules.catalogue.asset_check import check_asset_access

        for status_code, expected in [
            (401, AssetAvailability.AUTH_REQUIRED),
            (403, AssetAvailability.AUTH_REQUIRED),
            (404, AssetAvailability.NOT_FOUND),
        ]:
            mock_client = self._make_mock_client(response=self._make_response(status_code))

            with patch("bso.modules.catalogue.asset_check.assert_safe_url"):
                with patch("bso.modules.catalogue.asset_check.httpx.AsyncClient", return_value=mock_client):
                    result = await check_asset_access(
                        href="https://trusted.host/data.tif",
                        provider_id="earth_search",
                        collection_id="sentinel2_l2a_collection1",
                        item_id="test-item",
                        asset_key="red",
                        allowed_hosts=["trusted.host"],
                        timeout=1,
                    )

            assert result.availability == expected, f"status {status_code} gave {result.availability}"


# ---------------------------------------------------------------------------
# Discovery router tests (via TestClient)
# ---------------------------------------------------------------------------

class TestDiscoveryRouter:
    def _make_provider_config(self) -> ProvidersConfig:
        return ProvidersConfig(
            providers={
                "test_provider": ProviderConfig(
                    endpoint="https://example-stac.test/v1",
                    enabled=True,
                    max_items=5,
                    asset_hosts=["example-stac.test"],
                    collections={
                        "s2_l2a": CollectionConfig(id="sentinel-2-l2a", product_family="sentinel-2-l2a")
                    },
                )
            }
        )

    def _fake_adapter_page(self) -> SearchPage:
        item_dict = _load_item("earth_search_item.json")
        from bso.modules.catalogue.stac_adapter import _normalize_item
        c = _normalize_item(item_dict, "test_provider", "s2_l2a", "sentinel-2-l2a", BELLANDUR_AOI)
        return SearchPage(
            provider_id="test_provider",
            provider_endpoint="https://example-stac.test/v1",
            stac_collection_id="sentinel-2-l2a",
            items=[c],
            total_matched=1,
            truncated=False,
        )

    def test_unknown_provider_returns_422(self) -> None:
        from fastapi.testclient import TestClient
        from bso.main import app
        from bso.modules.catalogue.router import get_providers_config

        app.dependency_overrides[get_providers_config] = lambda: self._make_provider_config()
        client = TestClient(app)

        resp = client.post("/api/v1/discovery/search", json={
            "provider": "nonexistent",
            "collection": "s2_l2a",
            "aoi": BELLANDUR_AOI,
            "datetime": {"start": "2024-01-01T00:00:00Z", "end": "2024-03-31T23:59:59Z"},
        })
        assert resp.status_code == 422
        app.dependency_overrides.clear()

    def test_invalid_aoi_returns_422(self) -> None:
        from fastapi.testclient import TestClient
        from bso.main import app
        from bso.modules.catalogue.router import get_providers_config

        app.dependency_overrides[get_providers_config] = lambda: self._make_provider_config()
        client = TestClient(app)

        resp = client.post("/api/v1/discovery/search", json={
            "provider": "test_provider",
            "collection": "s2_l2a",
            "aoi": {"not": "a geometry"},
            "datetime": {"start": "2024-01-01T00:00:00Z", "end": "2024-03-31T23:59:59Z"},
        })
        assert resp.status_code == 422
        app.dependency_overrides.clear()

    def test_unknown_collection_returns_422(self) -> None:
        from fastapi.testclient import TestClient
        from bso.main import app
        from bso.modules.catalogue.router import get_providers_config

        app.dependency_overrides[get_providers_config] = lambda: self._make_provider_config()
        client = TestClient(app)

        resp = client.post("/api/v1/discovery/search", json={
            "provider": "test_provider",
            "collection": "landsat_c2",
            "aoi": BELLANDUR_AOI,
            "datetime": {"start": "2024-01-01T00:00:00Z", "end": "2024-03-31T23:59:59Z"},
        })
        assert resp.status_code == 422
        app.dependency_overrides.clear()

    def test_max_items_bounded_by_provider_config(self) -> None:
        """Requesting more items than provider.max_items must be silently capped."""
        from fastapi.testclient import TestClient
        from bso.main import app
        import bso.modules.catalogue.router as cat_router
        from bso.modules.catalogue.router import get_providers_config

        captured: list[int] = []

        _empty_page = SearchPage(
            provider_id="test_provider",
            provider_endpoint="https://example-stac.test/v1",
            stac_collection_id="sentinel-2-l2a",
            items=[],
            total_matched=None,
            truncated=False,
        )

        class FakeAdapter:
            def provider_id(self) -> str:
                return "test_provider"

            async def search(self, criteria: SearchCriteria) -> SearchPage:
                captured.append(criteria.max_items)
                return _empty_page

        # Patch the name in the router module directly (not via the import chain)
        original_cls = cat_router.StacCatalogueProvider
        cat_router.StacCatalogueProvider = lambda *a, **kw: FakeAdapter()  # type: ignore[assignment]
        try:
            app.dependency_overrides[get_providers_config] = lambda: self._make_provider_config()
            client = TestClient(app)

            resp = client.post("/api/v1/discovery/search", json={
                "provider": "test_provider",
                "collection": "s2_l2a",
                "aoi": BELLANDUR_AOI,
                "datetime": {"start": "2024-01-01T00:00:00Z", "end": "2024-03-31T23:59:59Z"},
                "maxItems": 50,  # > provider max_items (5), must be capped
            })
        finally:
            cat_router.StacCatalogueProvider = original_cls  # type: ignore[assignment]
            app.dependency_overrides.clear()

        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
        # max_items must be capped at provider_cfg.max_items (5)
        assert captured and captured[0] <= 5


# ---------------------------------------------------------------------------
# Live smoke tests (not run in CI)
# ---------------------------------------------------------------------------

@pytest.mark.live
class TestLiveDiscovery:
    @pytest.mark.asyncio
    async def test_copernicus_returns_items(self) -> None:
        from bso.config import settings
        from bso.modules.catalogue.providers import load_providers
        from bso.modules.catalogue.stac_adapter import StacCatalogueProvider

        cfg = load_providers(settings.providers_config_path)
        provider_cfg = cfg.get("copernicus")
        adapter = StacCatalogueProvider("copernicus", provider_cfg)

        criteria = SearchCriteria(
            provider_id="copernicus",
            collection_key="sentinel2_l2a",
            aoi=BELLANDUR_AOI,
            datetime_start="2024-01-01T00:00:00Z",
            datetime_end="2024-03-31T23:59:59Z",
            max_items=3,
        )
        page = await adapter.search(criteria)
        assert len(page.items) > 0
        assert page.provider_endpoint == provider_cfg.endpoint

    @pytest.mark.asyncio
    async def test_earth_search_returns_items(self) -> None:
        from bso.config import settings
        from bso.modules.catalogue.providers import load_providers
        from bso.modules.catalogue.stac_adapter import StacCatalogueProvider

        cfg = load_providers(settings.providers_config_path)
        provider_cfg = cfg.get("earth_search")
        adapter = StacCatalogueProvider("earth_search", provider_cfg)

        criteria = SearchCriteria(
            provider_id="earth_search",
            collection_key="sentinel2_l2a_collection1",
            aoi=BELLANDUR_AOI,
            datetime_start="2024-01-01T00:00:00Z",
            datetime_end="2024-03-31T23:59:59Z",
            max_items=3,
        )
        page = await adapter.search(criteria)
        assert len(page.items) > 0

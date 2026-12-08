"""E03 evidence registration and Sensor Passport tests.

Integration tests: require a running PostgreSQL instance with migrations applied.
Run with:  uv run pytest tests/test_e03_evidence.py -v -m integration

Fast unit tests for the passport assembler and registration use case internals
are deselectable with -m 'not integration'.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from bso.config import settings as _settings
from bso.modules.evidence.passport import _extract_bands, build_passport
from bso.modules.evidence.registration import _canonical_checksum

from tests.auth_helpers import dev_token

FIXTURES = Path(__file__).parent / "fixtures" / "stac"


def _load_item(name: str) -> dict[str, Any]:
    with (FIXTURES / name).open() as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Unit tests — no DB required
# ---------------------------------------------------------------------------

class TestPassportAssembler:
    def test_earth_search_bands_extracted(self) -> None:
        item_dict = _load_item("earth_search_item.json")
        bands = _extract_bands(item_dict)
        # Earth Search has eo:bands per asset; should produce many entries
        assert len(bands) > 0
        # Find the red band entry
        red = next((b for b in bands if b["assetKey"] == "red"), None)
        assert red is not None
        assert red["bandName"]["value"] == "B04"
        assert red["bandName"]["status"] == "REPORTED"
        assert red["nativeGridSpacingMetres"]["value"] == 10
        assert red["nativeGridSpacingMetres"]["status"] == "REPORTED"
        assert red["effectiveResolutionMetres"]["value"] is None
        assert red["effectiveResolutionMetres"]["status"] == "UNKNOWN"
        assert red["centerWavelengthMicrometres"]["value"] is not None

    def test_copernicus_bands_use_item_gsd(self) -> None:
        item_dict = _load_item("copernicus_item.json")
        bands = _extract_bands(item_dict)
        assert len(bands) > 0
        # Copernicus has no eo:bands; should still produce image asset entries
        item_gsd = item_dict["properties"].get("gsd")
        image_bands = [b for b in bands if b["nativeGridSpacingMetres"]["value"] is not None]
        if item_gsd is not None:
            assert len(image_bands) > 0
        for b in bands:
            # effective resolution always UNKNOWN
            assert b["effectiveResolutionMetres"]["status"] == "UNKNOWN"

    def test_full_passport_build(self) -> None:
        item_dict = _load_item("earth_search_item.json")
        passport = build_passport(
            version_id="ver-1",
            evidence_id="ev-1",
            version_number=1,
            platform="sentinel-2a",
            instrument="MSI",
            acquisition_start="2024-03-28T05:06:51+00:00",
            footprint=None,
            source_properties={},
            snapshot_id="snap-1",
            snapshot_checksum="abc123",
            retrieved_at="2026-11-30T10:00:00+00:00",
            item_dict=item_dict,
        )
        assert passport["evidenceVersionId"] == "ver-1"
        assert passport["acquisition"]["platform"]["value"] == "sentinel-2a"
        assert passport["acquisition"]["platform"]["status"] == "REPORTED"
        assert passport["quality"]["sceneCloudCoverPercent"]["status"] == "REPORTED"
        assert len(passport["bands"]) > 0
        assert passport["provenance"]["snapshotId"] == "snap-1"

    def test_missing_cloud_cover_becomes_unknown(self) -> None:
        # item_missing_props.json has eo:cloud_cover removed but still has platform
        item_dict = _load_item("item_missing_props.json")
        passport = build_passport(
            version_id="ver-1", evidence_id="ev-1", version_number=1,
            platform=None, instrument=None, acquisition_start=None,
            footprint=None, source_properties={},
            snapshot_id="snap-1", snapshot_checksum=None,
            retrieved_at="2026-11-30T10:00:00+00:00",
            item_dict=item_dict,
        )
        assert passport["quality"]["sceneCloudCoverPercent"]["status"] == "UNKNOWN"
        assert passport["quality"]["sceneCloudCoverPercent"]["value"] is None

    def test_absent_platform_becomes_unknown(self) -> None:
        # Minimal item dict with no platform or cloud cover
        item_dict = {"id": "x", "type": "Feature", "properties": {}, "assets": {}, "links": []}
        passport = build_passport(
            version_id="ver-1", evidence_id="ev-1", version_number=1,
            platform=None, instrument=None, acquisition_start=None,
            footprint=None, source_properties={},
            snapshot_id="snap-1", snapshot_checksum=None,
            retrieved_at="2026-11-30T10:00:00+00:00",
            item_dict=item_dict,
        )
        assert passport["acquisition"]["platform"]["status"] == "UNKNOWN"
        assert passport["acquisition"]["platform"]["value"] is None

    def test_checksum_is_deterministic(self) -> None:
        item_dict = _load_item("earth_search_item.json")
        c1 = _canonical_checksum(item_dict)
        c2 = _canonical_checksum(item_dict)
        assert c1 == c2
        assert len(c1) == 64  # SHA-256 hex

    def test_different_items_have_different_checksums(self) -> None:
        a = _load_item("earth_search_item.json")
        b = _load_item("copernicus_item.json")
        assert _canonical_checksum(a) != _canonical_checksum(b)


# ---------------------------------------------------------------------------
# Integration tests — require live DB with migrations applied
# ---------------------------------------------------------------------------

TEST_DSN = _settings.database_url.replace("+asyncpg", "", 1)


@pytest.mark.integration
class TestEvidenceRegistration:
    """Requires DATABASE_URL env var pointing to migrated test DB."""

    @pytest.fixture
    async def db_session(self):
        """AsyncSession with NullPool (no connection reuse) + always-rollback."""
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
        from sqlalchemy.pool import NullPool

        engine = create_async_engine(
            _settings.database_url,
            poolclass=NullPool,
        )
        factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
        async with factory() as session:
            trans = await session.begin()
            try:
                yield session
            finally:
                await trans.rollback()
        await engine.dispose()

    @pytest.fixture
    async def investigation_id(self, db_session):
        from sqlalchemy import text
        inv_id = uuid4()
        await db_session.execute(
            text("""
                INSERT INTO bso.investigation (id, slug, title, status, owner_actor_id)
                VALUES (CAST(:id AS uuid), :slug, :title, 'ACTIVE', (SELECT actor_id FROM bso.actor_identity WHERE issuer = 'bso-dev' AND subject = 'test'))
            """),
            {"id": str(inv_id), "slug": f"test-{inv_id}", "title": "Test Investigation"},
        )
        return inv_id

    def _make_fake_candidate(self, item_name: str):
        from bso.modules.catalogue.stac_adapter import _normalize_item
        item_dict = _load_item(item_name)
        return _normalize_item(item_dict, "earth_search", "sentinel2_l2a_collection1", "sentinel-2-c1-l2a")

    @pytest.fixture
    def providers_cfg(self):
        from bso.config import settings
        from bso.modules.catalogue.providers import load_providers
        return load_providers(settings.providers_config_path)

    async def test_register_creates_evidence(self, db_session, investigation_id, providers_cfg):
        from bso.modules.evidence.registration import register_evidence
        candidate = self._make_fake_candidate("earth_search_item.json")
        provider_cfg = providers_cfg.get("earth_search")

        result = await register_evidence(
            db=db_session,
            investigation_id=investigation_id,
            provider_id="earth_search",
            collection_key="sentinel2_l2a_collection1",
            provider_item_id=candidate.provider_item_id,
            notes="test registration",
            candidate=candidate,
            provider_cfg=provider_cfg,
        )

        assert isinstance(result.evidence_id, UUID)
        assert result.version_number == 1
        assert result.was_new_version is True
        from sqlalchemy import text
        key = (await db_session.execute(text(
            "SELECT a.identity_key FROM bso.evidence_version v JOIN bso.acquisition a ON a.id = v.acquisition_id"
            " WHERE v.evidence_id = CAST(:e AS uuid)"), {"e": str(result.evidence_id)})).scalar_one()
        assert key == "sentinel-2a|MGRS-43PGQ|GS2A_20240328T050651_045776"  # T03, baseline N05.10 removed

    async def test_idempotent_re_registration_returns_same_version(self, db_session, investigation_id, providers_cfg):
        from bso.modules.evidence.registration import register_evidence
        candidate = self._make_fake_candidate("earth_search_item.json")
        provider_cfg = providers_cfg.get("earth_search")
        kwargs = dict(
            db=db_session,
            investigation_id=investigation_id,
            provider_id="earth_search",
            collection_key="sentinel2_l2a_collection1",
            provider_item_id=candidate.provider_item_id,
            notes=None,
            candidate=candidate,
            provider_cfg=provider_cfg,
        )

        r1 = await register_evidence(**kwargs)
        r2 = await register_evidence(**kwargs)

        assert r1.evidence_id == r2.evidence_id
        assert r1.evidence_version_id == r2.evidence_version_id
        assert r2.was_new_version is False

    async def test_investigation_not_found_raises(self, db_session, providers_cfg):
        from bso.modules.evidence.registration import InvestigationNotFound, register_evidence
        candidate = self._make_fake_candidate("earth_search_item.json")
        provider_cfg = providers_cfg.get("earth_search")

        with pytest.raises(InvestigationNotFound):
            await register_evidence(
                db=db_session,
                investigation_id=uuid4(),   # non-existent
                provider_id="earth_search",
                collection_key="sentinel2_l2a_collection1",
                provider_item_id=candidate.provider_item_id,
                notes=None,
                candidate=candidate,
                provider_cfg=provider_cfg,
            )


@pytest.mark.integration
class TestEvidenceEndpoints:
    """HTTP-level integration tests via TestClient against a live DB."""

    @pytest.fixture(autouse=True)
    def _setup(self):
        from bso.main import app
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            self.client = client
            self.client.headers["Authorization"] = f"Bearer {dev_token(self.client, 'test')}"
            yield

    def test_register_into_unknown_investigation_is_404_before_provider_lookup(self):
        # Authorization runs before any provider validation or upstream call (M01-S3).
        resp = self.client.post(
            f"/api/v1/investigations/{uuid4()}/evidence",
            json={
                "provider": "nonexistent",
                "collection": "s2",
                "provider_item_id": "some-id",
            },
        )
        assert resp.status_code == 404

    def test_register_investigation_not_found_returns_404(self):
        from unittest.mock import AsyncMock

        from bso.modules.catalogue.stac_adapter import _normalize_item
        item_dict = _load_item("earth_search_item.json")
        candidate = _normalize_item(item_dict, "earth_search", "sentinel2_l2a_collection1", "sentinel-2-c1-l2a")

        fake_adapter = AsyncMock()
        fake_adapter.inspect.return_value = candidate

        import bso.modules.evidence.router as ev_router
        orig = ev_router.StacCatalogueProvider
        ev_router.StacCatalogueProvider = lambda *a, **kw: fake_adapter  # type: ignore[assignment]
        try:
            resp = self.client.post(
                f"/api/v1/investigations/{uuid4()}/evidence",
                json={
                    "provider": "earth_search",
                    "collection": "sentinel2_l2a_collection1",
                    "provider_item_id": candidate.provider_item_id,
                },
            )
        finally:
            ev_router.StacCatalogueProvider = orig  # type: ignore[assignment]

        assert resp.status_code == 404

    def test_sensor_passport_not_found_returns_404(self):
        resp = self.client.get(f"/api/v1/evidence-versions/{uuid4()}/sensor-passport")
        assert resp.status_code == 404

    def test_evidence_not_found_returns_404(self):
        resp = self.client.get(f"/api/v1/evidence/{uuid4()}")
        assert resp.status_code == 404

"""E04 — increment 4: asset download unit tests.

Tests the SSRF guard and scheme rejection without live HTTP.
"""

from __future__ import annotations

import pytest

from bso_worker.assets import DownloadError, download_cog


class TestDownloadSchemeValidation:
    """Validate that non-http(s) schemes and s3:// are rejected immediately."""

    @pytest.mark.asyncio
    async def test_s3_scheme_rejected(self) -> None:
        with pytest.raises(DownloadError, match="Unsupported scheme"):
            await download_cog(
                "s3://eodata/Sentinel-2/tile.tif",
                allowed_hosts=["eodata.dataspace.copernicus.eu"],
            )

    @pytest.mark.asyncio
    async def test_ftp_scheme_rejected(self) -> None:
        with pytest.raises(DownloadError, match="Unsupported scheme"):
            await download_cog(
                "ftp://example.com/tile.tif",
                allowed_hosts=["example.com"],
            )

    @pytest.mark.asyncio
    async def test_host_not_in_allowlist_rejected(self) -> None:
        with pytest.raises(DownloadError, match="not in the configured asset_hosts"):
            await download_cog(
                "https://evil.example.com/tile.tif",
                allowed_hosts=["cdn.dataspace.copernicus.eu"],
            )

    @pytest.mark.asyncio
    async def test_empty_allowlist_rejected(self) -> None:
        with pytest.raises(DownloadError, match="No asset_hosts configured"):
            await download_cog(
                "https://cdn.dataspace.copernicus.eu/tile.tif",
                allowed_hosts=[],
            )

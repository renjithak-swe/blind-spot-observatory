"""COG download and product publish.

download_cog: streams an asset URL to a local temp file; rejects s3:// (Copernicus)
              and validates against the SSRF allowlist.
publish_product: uploads a local file to MinIO/S3; returns the s3:// URI.

shortcut: no multipart chunked upload; fine for COGs up to a few GB in dev.
          Upgrade to aioboto3 multipart for large files in production.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import tempfile
from pathlib import Path
from typing import AsyncIterator

import httpx

from bso_domain.ssrf import SsrfError, assert_safe_url


class DownloadError(Exception):
    """Non-retryable download problem (bad scheme, SSRF, 4xx)."""
    retryable: bool = False


class DownloadRetryableError(Exception):
    """Transient download problem (network timeout, 5xx)."""
    retryable: bool = True


async def download_cog(
    url: str,
    allowed_hosts: list[str],
    dest_dir: str | None = None,
    *,
    timeout_seconds: float = 300.0,
) -> tuple[Path, str]:
    """Download COG at *url* to a temp file in *dest_dir*.

    Returns (local_path, sha256_hex).
    Raises DownloadError for non-retryable failures (bad scheme, SSRF, 4xx).
    Raises DownloadRetryableError for transient failures (timeout, 5xx).
    """
    from urllib.parse import urlparse
    scheme = urlparse(url).scheme
    if scheme not in ("http", "https"):
        raise DownloadError(
            f"Unsupported scheme {scheme!r} — Copernicus s3:// assets cannot be fetched directly"
        )

    try:
        assert_safe_url(url, allowed_hosts)
    except SsrfError as exc:
        raise DownloadError(str(exc)) from exc

    dest = Path(dest_dir) if dest_dir else Path(tempfile.mkdtemp())
    dest.mkdir(parents=True, exist_ok=True)
    suffix = Path(urlparse(url).path).suffix or ".tif"
    fd, tmp_path = tempfile.mkstemp(suffix=suffix, dir=dest)

    sha256 = hashlib.sha256()
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=timeout_seconds) as client:
            async with client.stream("GET", url) as resp:
                if resp.status_code == 404:
                    raise DownloadError(f"Asset not found (404): {url}")
                if 400 <= resp.status_code < 500:
                    raise DownloadError(f"Client error {resp.status_code}: {url}")
                if resp.status_code >= 500:
                    raise DownloadRetryableError(f"Server error {resp.status_code}: {url}")
                resp.raise_for_status()
                with os.fdopen(fd, "wb") as fh:
                    async for chunk in resp.aiter_bytes(chunk_size=1 << 20):
                        fh.write(chunk)
                        sha256.update(chunk)
                        fd = -1  # fd now owned by fh; prevent double-close
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise DownloadRetryableError(f"Network error: {exc}") from exc
    except (DownloadError, DownloadRetryableError):
        raise
    except Exception as exc:
        raise DownloadRetryableError(f"Unexpected download error: {exc}") from exc

    return Path(tmp_path), sha256.hexdigest()


async def publish_product(
    local_path: Path,
    s3_key: str,
    *,
    endpoint_url: str,
    access_key: str,
    secret_key: str,
    bucket: str,
    region: str,
) -> str:
    """Upload *local_path* to S3/MinIO at *s3_key*. Returns the s3:// URI."""
    import aioboto3  # type: ignore[import-untyped]

    session = aioboto3.Session(
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
    )
    async with session.client(
        "s3",
        endpoint_url=endpoint_url,
        use_ssl=endpoint_url.startswith("https"),
    ) as s3:
        with open(local_path, "rb") as fh:
            await s3.upload_fileobj(
                fh, bucket, s3_key,
                ExtraArgs={"ContentType": "image/tiff"},
            )
    return f"s3://{bucket}/{s3_key}"

"""AOI window reads over HTTP ranges, through the SSRF-pinned client (M04-S3).

rasterio's `opener=` hands GDAL a Python file object, so every byte GDAL reads passes through the
same guard as a whole-file download: allowlisted host, connect-time IP check (no rebinding), each
redirect hop re-checked, a byte budget. Every range request carries `If-Match` with the ETag of the
first response, so the object cannot change between reads (a changed object gives 412 and fails).
"""

from __future__ import annotations

import logging
import re
from collections import OrderedDict
from typing import Any

import httpx
from bso_domain.ssrf import MAX_REDIRECTS, SsrfError, assert_safe_url, next_hop, pinned_sync_client

from bso_worker.assets import DownloadError, DownloadRetryableError, _caused_by_ssrf

BLOCK = 64 * 1024      # measured 2026-12-09 (M04-S3 study): 64 KiB beat 16 and 256 KiB on a real COG
MAX_BLOCKS = 256       # block cache bound: 16 MiB
_RANGE = re.compile(r"bytes (\d+)-(\d+)/(\d+)")
# httpx logs every request URL at INFO, which would write a signed query into the log.
logging.getLogger("httpx").setLevel(logging.WARNING)


class ObjectChanged(DownloadError):
    """The object is no longer the version that was (or is to be) read: its ETag differs."""


class RangeReader:
    """Read-only, seekable file object over one remote object. `expected_etag` pins the object
    version from the first request on (replay, T34): another version raises ObjectChanged."""

    def __init__(self, url: str, allowed_hosts: list[str], *, max_bytes: int,
                 timeout: float = 60.0, client: httpx.Client | None = None,
                 expected_etag: str | None = None, query: str | None = None) -> None:
        # `query` is a short-lived access signature: sent with each request, never part of `url`,
        # so it cannot reach a manifest, an error message or a pin.
        self._query = query
        try:
            assert_safe_url(url, allowed_hosts)
        except SsrfError as exc:
            raise DownloadError(str(exc)) from exc
        self.url = url
        self.bytes_read = 0
        self.requests = 0
        self.failure: DownloadError | DownloadRetryableError | None = None  # GDAL wraps what read() raises
        self._max = max_bytes
        self._pos = 0
        self._blocks: OrderedDict[int, bytes] = OrderedDict()
        self._client = client or pinned_sync_client(timeout)
        try:
            for _hop in range(MAX_REDIRECTS + 1):
                try:
                    first, _ = self._get(self.url, 0, 0, etag=expected_etag)
                except ObjectChanged as exc:
                    raise ObjectChanged(f"the recorded version {expected_etag} is no longer served") from exc
                try:
                    target = next_hop(self.url, first, allowed_hosts)
                except SsrfError as exc:
                    raise DownloadError(str(exc)) from exc
                if target is None:
                    break
                if query:
                    raise DownloadError("a signed read was redirected")
                self.url = target
            else:
                raise DownloadError(f"More than {MAX_REDIRECTS} redirects")
            m = _RANGE.fullmatch(first.headers.get("content-range", ""))
            if not m:
                raise DownloadError("server did not return a byte range (no Content-Range)")
            self.size = int(m.group(3))
            self.etag: str | None = first.headers.get("etag")
            if not self.etag:
                raise DownloadError("no ETag: the object could change between range reads")
            if expected_etag is not None and self.etag != expected_etag:
                raise ObjectChanged(f"object is {self.etag}, not the recorded {expected_etag}")
            self.last_modified = first.headers.get("last-modified")
        except BaseException:
            self._client.close()
            raise

    # -- HTTP --------------------------------------------------------------------------------
    def _get(self, url: str, start: int, end: int, etag: str | None,
             retried: bool = False) -> tuple[httpx.Response, bytes]:
        """Streamed: the status is checked before any body byte is read, and no more than the
        requested range or the budget is ever held (a server ignoring Range cannot fill memory)."""
        headers = {"Range": f"bytes={start}-{end}"}
        if etag:
            headers["If-Match"] = etag
        want = end - start + 1
        try:
            signed = f"{url}?{self._query}" if self._query else url
            with self._client.stream("GET", signed, headers=headers) as r:
                self.requests += 1
                if r.is_redirect:
                    return r, b""
                self._check(r)
                body = bytearray()
                for chunk in r.iter_bytes():
                    body += chunk
                    self.bytes_read += len(chunk)
                    if self.bytes_read > self._max:
                        raise DownloadError(f"range reads exceeded {self._max} bytes")
                    if len(body) > want:
                        raise DownloadError("server sent more than the requested range")
                return r, bytes(body)
        except httpx.ConnectError as exc:
            if _caused_by_ssrf(exc):
                raise DownloadError(f"Blocked at connect: {self._redact(exc)}") from (None if self._query else exc)
            raise DownloadRetryableError(f"Network error: {self._redact(exc)}") from (None if self._query else exc)
        except httpx.RemoteProtocolError as exc:
            # Servers drop idle kept-alive connections (S3 did, M05-S1); the client then reconnects.
            # A ranged GET pinned by If-Match is safe to repeat, once.
            if retried:
                raise DownloadRetryableError(f"Network error: {self._redact(exc)}") from (None if self._query else exc)
            return self._get(url, start, end, etag, retried=True)
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise DownloadRetryableError(f"Network error: {self._redact(exc)}") from (None if self._query else exc)

    def _redact(self, exc: BaseException) -> str:
        return str(exc).replace(self._query, "[signature]") if self._query else str(exc)

    def _check(self, r: httpx.Response) -> None:
        if r.status_code == 412:
            raise ObjectChanged("object changed (ETag no longer matches)")
        if r.status_code >= 500 or r.status_code == 429:
            raise DownloadRetryableError(f"Server error {r.status_code}: {self.url}")
        if r.status_code != 206:
            raise DownloadError(f"expected 206 Partial Content, got {r.status_code}: {self.url}")

    def _fetch(self, first: int, last: int) -> None:
        """Blocks first..last (inclusive) in one request: GDAL reads a whole tile per read()."""
        start, end = first * BLOCK, min((last + 1) * BLOCK, self.size) - 1
        r, body = self._get(self.url, start, end, self.etag)
        if r.headers.get("etag") not in (None, self.etag):
            raise ObjectChanged("object changed during the read (ETag differs)")
        if len(body) != end - start + 1:
            raise DownloadError("short range response")
        for i in range(first, last + 1):
            self._blocks[i] = body[(i - first) * BLOCK:(i - first + 1) * BLOCK]
            self._blocks.move_to_end(i)
        while len(self._blocks) > MAX_BLOCKS:
            self._blocks.popitem(last=False)

    def _block(self, i: int) -> bytes:
        if i not in self._blocks:
            self._fetch(i, i)
        self._blocks.move_to_end(i)
        return self._blocks[i]

    # -- file object (what rasterio's opener needs: read, seek, tell, close) --------------------
    def read(self, n: int = -1) -> bytes:
        try:
            return self._read(n)
        except (DownloadError, DownloadRetryableError) as exc:
            self.failure = exc
            raise

    def _read(self, n: int) -> bytes:
        end = self.size if n is None or n < 0 else min(self.size, self._pos + n)
        if end > self._pos:  # one request for the missing run this read needs (bounded by the cache)
            first, last = self._pos // BLOCK, (end - 1) // BLOCK
            missing = [i for i in range(first, last + 1) if i not in self._blocks]
            if missing and len(missing) == missing[-1] - missing[0] + 1 and len(missing) <= MAX_BLOCKS // 2:
                self._fetch(missing[0], missing[-1])
        out = bytearray()
        while self._pos < end:
            blk = self._block(self._pos // BLOCK)
            off = self._pos % BLOCK
            take = blk[off: off + (end - self._pos)]
            if not take:
                raise DownloadError("short range response")
            out += take
            self._pos += len(take)
        return bytes(out)

    def seek(self, offset: int, whence: int = 0) -> int:
        self._pos = {0: offset, 1: self._pos + offset, 2: self.size + offset}[whence]
        return self._pos

    def tell(self) -> int:
        return self._pos

    def close(self) -> None:
        """GDAL may close and reopen the same name; the HTTP client lives until dispose()."""

    def dispose(self) -> None:
        self._client.close()

    def __enter__(self) -> RangeReader:
        return self

    def __exit__(self, *exc: object) -> None:
        """rasterio's callable-opener adapter uses `with opener(path) as f` just to read the size."""

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def identity(self) -> dict[str, Any]:
        """What was read (invariant 5): the object version, not a hash of bytes never fetched."""
        return {"read_from": self.url, "etag": self.etag, "last_modified": self.last_modified,
                "size": self.size, "bytes_read": self.bytes_read, "requests": self.requests,
                # ARCHITECTURE §92: record the ETag limitation. Earth Search sends no x-amz-version-id
                # and multipart ETags (`…-29`) are not content digests (checked 2026-12-09).
                "digest": None, "identity_limitation": "ETag pins the object version; it is not a verified content digest"}


def opener_for(reader: RangeReader, name: str) -> Any:
    """rasterio opener serving exactly one name; GDAL's probes for sidecar files (.ovr, .aux.xml,
    .msk) get FileNotFoundError instead of new requests."""
    def _open(fp: str, mode: str = "rb") -> RangeReader:
        if fp != name or "w" in mode or "+" in mode:
            raise FileNotFoundError(fp)
        return reader
    return _open

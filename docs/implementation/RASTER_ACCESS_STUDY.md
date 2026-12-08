# Raster access efficiency study (M04-S3)

Date: 2026-12-09. Decision: D-M04-3. Scope: how the worker reads Sentinel-2 L2A band COGs from Earth Search for an AOI-bounded operation.

## Question

Today's worker downloads each whole band (B04 238.6 MB, B08 244.5 MB) to read a 274 × 224 px AOI window. Real NDVI jobs took 225–1417 s for a 220 KB output (D-F-12). Which supported access method is the simplest that is still scientifically correct and secure, and that keeps the existing raster-delivery architecture?

## Sources (primary)

- rasterio 1.5.2 / GDAL 3.12.2, as pinned in the worker: the `rasterio.open` docstring (`opener`: a callable `(fp, mode)` returning an object with read, seek, tell and close) and `rasterio/_vsiopener.pyx`. The source shows a callable opener is also invoked once as `with opener(path) as f` to read the size, and sidecar names are probed through the same opener.
- Earth Search objects, live: `Accept-Ranges: bytes`, a stable `ETag` per object (multipart form `…-29`, so not a content MD5), and `Content-Range` on ranged GETs.

## Methods measured (live, same item S2C_T43PGQ_20261123T052047_L2A, same AOI)

| Method | Transfer | Duration | Peak RSS | Pixels | Inside the SSRF guard? |
|---|---|---|---|---|---|
| Whole-file download, then local window read (current) | 483 MB (B04 + B08) | 225–1417 s per job (D-F-12) | 91 MB (SCL run) | reference | yes |
| GDAL `/vsicurl/` window read | ≤ 1.34 MB (read() upper bound) | 4.2 s | 96 MB | = pinned (B04, B08 hashes equal) | **no**: GDAL's curl resolves, connects and redirects on its own |
| **Pinned range reader through rasterio `opener=`** | 3.54 MB counted (4 requests per band) | 17.2 s | 99 MB | = vsicurl (B04, B08); = whole-file path (SCL) | **yes** |
| Approved asset staging (copy to MinIO first) | whole file once, then window reads | dominated by the first copy | — | — | yes, but still downloads the full band once |

Pixel equality evidence:
- B04 window: sha256 `53cb8a057b80c684…` by pinned and vsicurl. B08: `221b6d8d5805207b…` by both.
- SCL window (137 × 112 px): `b65eae846de7e45b…` by the whole-file download path and by the pinned reader.
- Unit test (`worker/tests/test_m04_rangefile.py`): a 2048² tiled deflate GeoTIFF window read through the reader is array-equal to the in-memory whole-file read, using under 1/3 of the bytes.

Block size, measured on B04 (each request costs about 0.25 s of latency on this link):
- 256 KiB: 15.9 s;
- 64 KiB: 11.2 s;
- 16 KiB: 33.9 s;
- 64 KiB with one request per contiguous missing run: 8.7 s and 1.77 MB (adopted).

Real end-to-end job after adoption (`make storage-check`, shipped compose, real worker): **NDVI SUCCEEDED in 25 s** (before: 225–1417 s). The stored object matches the manifest sha256 (220 386 bytes); the tile authorisation checks still pass.

## Decision

Adopt the pinned range reader for the NDVI operation (`worker/src/bso_worker/rangefile.py`):
- every byte passes the same guard as before: allowlisted host, IP check at connect time (no rebinding window; sync twin `pinned_sync_client`), each redirect hop re-checked once at open, and the per-input byte budget (`max_download_bytes`);
- every range request carries `If-Match: <first ETag>`: a replaced object fails with 412 and never mixes versions;
- GTiff driver only, so a disguised VRT still cannot make GDAL fetch other URLs; sidecar probes get `FileNotFoundError` without a request;
- the block cache is bounded at 16 MiB.

No GDAL network option is needed, because GDAL never opens a socket on this path.

Input identity changes: the manifest records each input's href, `read_from` (the URL after redirects), `etag`, `size`, `last_modified`, `bytes_read` and `requests`. It no longer records a sha256 of the whole file, because the whole file is no longer fetched. The ETag pins the exact object version that was read. A hash of the read bytes would not identify the object, so none is recorded.

Not adopted:
- `/vsicurl/`: fastest, but outside the SSRF guard. Using it would need GDAL-level host, redirect and DNS controls that duplicate the guard.
- Staging whole bands: it keeps the full transfer.
- Reusable staged sources and a cross-job cache: no measured need at 25 s per job. A shared cache would add invalidation and authorisation questions about who may reuse whose fetched bytes.

Staging the **AOI clip** (not the band) for display is M04-S4.

## Limits

- The 1.34 MB vsicurl figure is a read() upper bound; the pinned figure is exact.
- The pinned reader reads about 2.6× more bytes than vsicurl. GDAL's own curl merges and trims ranges more tightly. The cost is seconds, not minutes.
- No product-level checksum from the old path existed, so equality is shown at band-window level, not on the NDVI output file.
- One link, one day, one item. Durations vary with the network (D-F-12 saw 0.35 MB/s at times).
- With no AOI, a job would read whole bands through the budget. The method limit already requires an AOI for `sentinel2_ndvi` (M03-S1b).

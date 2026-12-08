# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** `5cca754` (M02-S3 paging) + uncommitted M02-S4 SSRF work

## Active task
Owner batch (D-S1A-4): … M02-S2B ✅ → **M02-S3 (implemented `ee1fcde`, `563f4ce`, `05e70eb`, `5cca754`; review was running when the session hit its usage limit; its result is lost: re-run the review)** → M02-S4 (started) → M02-S5 → `M01_M02_FOUNDATION_REPORT.md`. Do not start M03+.

## Last verified result
`make test` on the working tree: 260 API + 30 worker, exit 0. `make ratchet`: **exit 2**. The uncommitted `packages/domain/src/bso_domain/ssrf.py` adds 2 mypy `misc` errors and 1 `no-any-return`. Last `make ci-local`: `b14a031` (exit 0). Not yet re-run for S3.

## Uncommitted (M02-S4 part 1, SSRF): `packages/domain/{pyproject.toml,src/bso_domain/ssrf.py}`, `uv.lock`, `worker/src/bso_worker/assets.py`, `apps/api/src/bso/modules/catalogue/{ssrf.py,asset_check.py}`
Global-only IPs (embedded IPv4 forms too), https only, no credentials, default port only, pinned connect-time IP check (`PinnedBackend` swaps httpx `transport._pool`), manual redirect hops (`next_hop`), 400 MiB download cap, partial file removed on failure.

## Exact next action
1. Fix the 3 mypy errors in `ssrf.py` (subclassing the untyped `httpcore.AsyncNetworkBackend`; the `connect_tcp` return), then commit, gated on the exit codes of `make ratchet` and `make test`, never on a pipe.
2. SSRF tests (`packages`/API): loopback, private, link-local, 169.254.169.254, IPv6 `::1`, `fe80::`, `::ffff:10.0.0.1`, `64:ff9b::a00:1`, `2002:0a00::`, credentials, port, http, `/vsicurl/`, redirect to an unlisted host or a private IP. Pinning proof: allowlist `localhost` plus a local server must be refused at connect.
3. Re-run the M02-S3 Opus review; fix its findings; S3 memory docs (PROJECT_STATE ledger, DECISION_LOG D-S3-1 with single-instance limits, Redis not needed, residuals); `make ci-local`.
4. M02-S4 remainder:
   - API raster endpoint `GET /api/v1/rasters/{manifest_id}/tiles/{z}/{x}/{y}.png`: policy check through `processing_job`; s3 URI from the DB only; fixed render parameters; `Cache-Control: private, no-store`.
   - TiTiler unpublished, on an internal network with storage only (no egress).
   - Web `ComparisonMapView`: use the API tile URL plus MapLibre `transformRequest` with Authorization; drop `TITILER_BASE`.
   - Verify that the browser cannot reach `:8080`.
5. M02-S5: **the worker never executes jobs.** `queue.poll_jobs` is a sleep-only placeholder. Build the claim → lease/heartbeat → fenced publish loop from the existing `claim.py`/`manifest.py` and the integration tests listed in the owner brief.
6. Then `M01_M02_FOUNDATION_REPORT.md`.

## Blockers / owner items
- Remote GitHub Actions and actionlint: pending owner push (D-S1-11). Do not claim remote CI.
- Truncated section 4 of the S1A approval: ask the owner whether more followed.
- Toolchain: `source ~/.nvm/nvm.sh && nvm use 24.23.0` before `make ci-local`.
- Owner decisions recorded in D-S2B-1: backups target/retention; image signing needs a registry.
- Optional: `docker builder prune` clears old local build layers that held `apps/api/.env` (never left the machine).

## Known product limitations (recorded)
Copernicus thumbnails disabled (D-S1A-2). Web token in `localStorage` until the M01-S4 session cookie. Dev sign-in is username-only (dev/test). S3 deferred residuals: DECISION_LOG D-M01-6. S2B open items: D-S2B-1.

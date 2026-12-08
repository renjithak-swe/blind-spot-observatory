# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** `fdedb70` (M02-S3 review fixes)

## Active task
Owner batch (D-S1A-4): … M02-S2B ✅ → M02-S3 ✅ (`fdedb70`, review fixed, D-S3-1) → **M02-S4 (SSRF part done `b1b9450`; raster delivery next)** → M02-S5 → `M01_M02_FOUNDATION_REPORT.md`. Do not start M03+.

## Last verified result
`make ci-local` at `fdedb70`: exit 0, 0 failed steps (307 API + 30 worker, ratchet ruff 59 / mypy 59, e2e 18).

## Exact next action
1. M02-S4 raster delivery:
   - API `GET /api/v1/rasters/{manifest_id}/tiles/{z}/{x}/{y}.png`: policy check through the job's experiment and investigation; s3 URI from the DB only; fixed render parameters; `Cache-Control: private, no-store`.
   - TiTiler unpublished, on an internal network with storage only (no egress).
   - Web `ComparisonMapView`: use the API tile URL plus MapLibre `transformRequest` with Authorization; drop `TITILER_BASE`.
   - Prove that the browser cannot reach TiTiler. Then run the S4 review.
2. M02-S5: **the worker never executes jobs.** `queue.poll_jobs` is a sleep-only placeholder. Build the claim → lease/heartbeat → fenced publish loop and the owner-listed integration tests. Remove the 24 h quota window shortcut once jobs terminate.
3. `M01_M02_FOUNDATION_REPORT.md`.

## Blockers / owner items
- Remote GitHub Actions and actionlint: pending owner push (D-S1-11). Do not claim remote CI.
- Truncated section 4 of the S1A approval: ask the owner whether more followed.
- Toolchain: `source ~/.nvm/nvm.sh && nvm use 24.23.0` before `make ci-local`.
- Owner decisions recorded in D-S2B-1: backups target/retention; image signing needs a registry.
- Optional: `docker builder prune` clears old local build layers that held `apps/api/.env` (never left the machine).

## Known product limitations (recorded)
Copernicus thumbnails disabled (D-S1A-2). Web token in `localStorage` until the M01-S4 session cookie. Dev sign-in is username-only (dev/test). S3 deferred residuals: DECISION_LOG D-M01-6. S2B open items: D-S2B-1.

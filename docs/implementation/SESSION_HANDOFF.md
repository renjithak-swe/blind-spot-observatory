# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** `b14a031` (M02-S2B review fixes) + memory commit

## Active task
Owner batch (D-S1A-4): S1A ✅ → S2A ✅ → M01-S1 ✅ → M01-S2 ✅ → M01-S3 ✅ → M02-S2B ✅ → **M02-S3 compute admission / abuse protection (next)** → M02-S4 → M02-S5 → `M01_M02_FOUNDATION_REPORT.md`. Do not start M03+.

## Last verified result
`make ci-local` at `b14a031` (Node 24.23.0): exit 0, 12 steps. 231 API + 30 worker, ratchet ruff 66 / mypy 63, compose-check, web checks, 18 e2e.

## Exact next action (M02-S3), plan agreed with advisor
Findings so far: STAC calls already run in `asyncio.to_thread` (provider timeout 30 s); `pyproj` is a declared API dependency; check whether mixed naive/aware datetimes in `DatetimeRange` give a 500 (TypeError).
1. Pure ASGI body cap (counts bytes from `receive`, 413; test a lying Content-Length and a chunked body).
2. One shared AOI + date validator (discovery search, `POST /investigations/{id}/aoi`, experiment creation): count vertices/depth on the raw dict before shapely; coordinate ranges with `not (lo <= x <= hi)` (NaN, Infinity, booleans); reject `crs`; shapely validity; geodesic area (pyproj) ≤ setting; date span ≤ setting, end ≤ now + margin.
3. In-process limiter: token bucket keyed by actor id, else peer address; never `X-Forwarded-For` (uvicorn `--no-proxy-headers` in the Dockerfile CMD, checked in the image); non-blocking upstream semaphore → 503 + Retry-After; 429 + Retry-After; injectable clock; `reset()` in an autouse conftest fixture; dev-login rate limit (each new username creates an actor). Document single-instance limits.
4. Migration 0022: idempotency key unique per experiment (was global; leaks); `requested_by_actor_id` on processing_job; per-actor and global active-job quotas (not per investigation); pixel-budget estimate before insert (unknown size is never small).
5. Shared `limit`/`offset` dependency on every list, ORDER BY with a unique tiebreaker, no totals.
6. Tests: provider call count 0 on every rejection; semaphore held by a blocked fake → 503; clock advanced, no sleeps. Opus review, fixes, memory, `make ci-local`.

## Blockers / owner items
- Remote GitHub Actions and actionlint: pending owner push (D-S1-11). Do not claim remote CI.
- Truncated section 4 of the S1A approval: ask the owner whether more followed.
- Toolchain: `source ~/.nvm/nvm.sh && nvm use 24.23.0` before `make ci-local`.
- Owner decisions recorded in D-S2B-1: backups target/retention; image signing needs a registry.
- Optional: `docker builder prune` clears old local build layers that held `apps/api/.env` (never left the machine).

## Known product limitations (recorded)
Copernicus thumbnails disabled (D-S1A-2). Web token in `localStorage` until the M01-S4 session cookie. Dev sign-in is username-only (dev/test). S3 deferred residuals: DECISION_LOG D-M01-6. S2B open items: D-S2B-1.

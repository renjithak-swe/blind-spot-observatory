# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** see `git log -1`

## Standing approval: read first
**`M03_M07_BATCH_APPROVAL.md` (D-B-0) is active.** It covers continuous execution through M07:
- no per-slice or per-module approval, and do not stop after a plan or a module;
- stop only for its §14 reasons;
- no push and no deployment;
- not M08+, not M15.

## Done this session
- Foundation F-11 (`692fd43`): review fixes, backup/restore drill **0 failed** (D-F-13), worker If-None-Match, bucket versioning, isolated override publishes only the API.
- M03-S1a (`7f10554`): place search broker `POST /api/v1/places/search`; the browser calls no geocoder; no geometry in URLs (D-M03-1).
- M03-S1b (`620241d`): canonical AOI (`admission.aoi_facts`), `POST /api/v1/aoi/validate`, NDVI method limit 25 km² (T01), stale-safe Explore discovery (T30) (D-M03-2).

- M03-S2: guest → signed-in handoff (D-M03-3), real-stack journey passed. Clean-clone `make ci-local` at `6fbfa2d`: 0 failed.

## Active task
Rest of M03:
- An analysis-area refine control: a map click selects ~226 km², but NDVI needs ≤25 km² (the server enforces it already).
- Bbox and coordinate entry through `/aoi/validate` (DiscoveryPanel w/s/e/n).
- Studio discovery keyed and abortable (T30 is covered on Explore only).
- Accessibility T24.
- M03 DoD report.

## Open foundation items
- M02 rows updated (`a0a5b28`). Re-run clean-clone `make ci-local` at the batch's final HEAD (e2e ports 4173/5174 must be free).
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`.

## Exact next action
1. Rest of M03 (accessibility T24, coordinate/bbox entry through `/aoi/validate`).
3. Then M04 per the batch approval (COG window reads need the SSRF controls in D-F-12 first).

## Dev stack
- `docker compose -p infra -f infra/docker-compose.yml -f <scratch>/dev-noport.yml up -d`
- Vite at http://localhost:5173.
- The isolated override no longer clashes on 5432, so the plain dev compose now works too.

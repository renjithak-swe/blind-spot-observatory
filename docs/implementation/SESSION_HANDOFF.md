# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-09 · **Branch:** `100x/bso-product-design` · **HEAD:** see `git log -1`

## Standing approval: read first
**`M03_M07_BATCH_APPROVAL.md` (D-B-0) is active.** It covers continuous execution through M07:
- no per-slice or per-module approval, and do not stop after a plan or a module;
- stop only for its §14 reasons;
- no push and no deployment;
- not M08+, not M15.

## Done
- Foundation closure, M03 (S1a–S3) and **M04 (S1–S4b), verified locally**: report sections in `M03_M07_OBSERVATION_REPORT.md`; decisions D-M04-1..6; `RASTER_ACCESS_STUDY.md`.
- M04 highlights:
  - honest discovery (Earth Search ignored the cloud filter silently; fixed);
  - acquisition identity key (0027);
  - guarded AOI range reads: real NDVI 25 s, was up to 1417 s;
  - Sensor Passport licence snapshot (0028); its UI had never matched the API;
  - source previews through the job pipeline;
  - T22 live checks in `make storage-check`;
  - basemap labelled not evidence.
- Gates read pass **and** fail lines plus exit codes (ledger correction in D-M04-2).

## Active task: M05 — scientific comparison and processing (approval §7; DoD in BSO_Module_Definition_of_Done.md)
Known defects to fix first (D-M04-6):
- The ProcessingPanel NDVI form submits two inputs to the one-scene `sentinel2_ndvi 1.0.0`, so it always fails with INPUT_COUNT_UNSUPPORTED.
- Check that the form sends the AOI (approval §7 says it sends none; it sends `aoi!.id` now, so verify).

Then:
- asset-specific calibration from the passport representation (`raster:bands` scale/offset), preventing double calibration. The worker's −1000 baseline rule must not stack on provider scale/offset;
- nodata, SCL cloud/quality masks with categorical (nearest) resampling, grid alignment, common validity mask;
- golden arrays (T04, T05, T07, T33, T34);
- server-side compatibility (block numeric subtraction across incompatible properties; visual-only stays);
- area-weighted stats;
- manifest replay within tolerance;
- reconcile the 25 km² / 250 000-cell target with the 5e7-pixel infrastructure ceiling, keeping discovery, method and infrastructure limits separate.

## Open items
- Shed tiles (503) are not retried by the map; evidence version numbers count across investigations.
- Clean-clone `make ci-local` at the batch's final HEAD (e2e ports 4173/5174 must be free).
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`.

## Dev stack
- `docker compose -p infra -f infra/docker-compose.yml -f <scratch>/dev-noport.yml --profile storage --profile tiler up -d --quiet-pull` (dev DB at migration 0028).
- Vite at http://localhost:5173.
- `make storage-check`: real chain incl. NDVI, source preview and T22 (about 2.5 min).

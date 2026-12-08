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
- Foundation closure and M03 (S1a–S3): see PROJECT_STATE; M03 report section written.
- M04-S1 `42a5b56`: honest discovery (D-M04-1). Pages to the cap; provider links held to the endpoint host; cloud filter by CQL2, else the `query` extension (Earth Search), else locally with an unknown total; outcome codes; no fallback provider. Explore and studio use Earth Search.
- M04-S2 `f01741e`: acquisition identity key (D-M04-2), migration 0027. Ledger correction: a hidden e2e failure since M03-S3 (`tail -1` hid it); gates now read pass and fail lines and exit codes.
- M04-S3 `a37573b` + follow-up: guarded AOI range reads (D-M04-3, RASTER_ACCESS_STUDY.md). Real NDVI job 25 s, was up to 1417 s. Follow-up:
  - streamed range responses (status checked before the body; never more than the range or the budget);
  - ETag limitation recorded in the manifest;
  - evidence discovery panel defaults to Earth Search;
  - distinct failure text (e2e for 504, 502, 422).

## Active task: M04-S4
- **Source preview.** An AOI clip of the visual/TCI asset, if the item has one, produced as a job in the existing pipeline: worker RangeReader → publish fence → manifest → tiler read-only key. The API never fetches rasters. Label it "source preview of evidence version X", never an analysis product.
- **Sensor Passport.** Add:
  - the license and license link, snapshotted at registration from the live collection;
  - the baseline (`s2:processing_baseline` or `processing:version`);
  - the snapshot id and checksum;
  - `raster:bands` scale and offset per asset, beside the worker's −1000 rule.
- **T22.** Map the existing M02-S4 tile tests first. Build only the gaps: a concurrent panning burst against the real tiler; a tiler memory limit with a bounded OOM test (check `mem_limit` first).
- **Audit placeholder or fallback imagery** near observations.
- Then the M04 report section, and the M04 module row → verified.

## Open items
- Clean-clone `make ci-local` at the batch's final HEAD (e2e ports 4173/5174 must be free).
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`.

## Dev stack
- `docker compose -p infra -f infra/docker-compose.yml -f <scratch>/dev-noport.yml up -d --quiet-pull` (dev DB at migration 0027).
- Vite at http://localhost:5173.

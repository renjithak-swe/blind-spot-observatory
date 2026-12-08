# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** `89bee88`

## Standing approval: read first
**`M03_M07_BATCH_APPROVAL.md` (D-B-0) is active.** It covers continuous execution through M07:
- no per-slice or per-module approval, and do not stop after a plan or a module;
- stop only for its §14 reasons;
- no push and no deployment;
- not M08+, not M15.

## Active task
Foundation closure (owner items 1–10, D-F-*). The work happens before M03-S1.
1. **Running:** the backup drill (`scripts/backup.py drill`; log in the session scratchpad; disposable projects `bso-drill-*`, port 18000).
2. **Uncommitted, tested (380 API + 62 worker; ratchet ok):** independent review fixes D-F-11:
   - `recovery.py`, `manage.py`, migration 0025;
   - `policy.HIDDEN_FROM_OTHERS`;
   - `main.py`: the gate fails closed on `OSError`;
   - worker `jobs.py`: `put_object` with `If-None-Match`;
   - `storage-init.sh`: bucket versioning;
   - `scripts/{backup,storage_check,image_scan}.py`;
   - the dev API gets the tiler key;
   - the tests.
3. Storage check run 5 passed: 0 failed, 1497 s; the real NDVI job took 1417 s for a 220 KB output (transfer-bound, D-F-12).

## Exact next action
1. When the drill passes:
   - record its timings in PROJECT_STATE and `BACKUP_RESTORE.md`;
   - commit the review fixes and `backup.py`;
   - fix `infra/docker-compose.isolated.yml` so db and api host ports never clash with dev (db `ports: !reset []`).
2. Update the M02 rows of the foundation report §4 (backup/restore verified), and record the remaining M01/M02 conditions.
3. Run `make ci-local` from a clean clone of the final HEAD, and record the result.
4. Start M03 (`ROADMAP.md`; the foundation report §19 recommends the first slice).

The whole-scene download problem (D-F-12) goes to M04/M05: COG range/window reads through the existing SSRF guard.

## Blockers / owner items (do not block engineering)
- Real Auth0 tenant (`AUTH0_SETUP.md`): production authentication stays off until it is verified.
- Remote GitHub Actions: pending an owner push. Never claim remote CI.
- Docker build-cache `.env` exposure and secret rotation: D-F-9. No blanket pruning; never read the credentials.
- Scientific validation, consent, ethics and governance stay collaborative release conditions.

## Running app
`/run-bso` skill (`.claude/skills/run-bso/`): dev stack + Vite at http://localhost:5173, driven by its Playwright `driver.mjs`.
Toolchain: `source ~/.nvm/nvm.sh && nvm use 24.23.0`.

# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-09 · **Branch:** `100x/bso-product-design` · **HEAD:** see `git log -1`

## Standing approval: read first
**`M03_M07_BATCH_APPROVAL.md` (D-B-0) is active.** It covers continuous execution through M07:
- no per-slice or per-module approval;
- stop only for its §14 reasons;
- no push and no deployment;
- not M08+, not M15.

## Done
- Foundation, M03, M04, M05 verified locally (report: `M03_M07_OBSERVATION_REPORT.md`). M05 reviewer release condition open.
- M06-S1 spatial missingness + Missing Map (D-M06-1).
- **M06-S2 temporal availability (D-M06-2)**: `POST /api/v1/investigations/{id}/temporal-availability`, pure classifier `modules/blindspots/temporal.py` (policy `s2-l2a-temporal/1`), UI section under the Missing Map. Verified: tests, e2e, live endpoint, real UI.

## Owner question pending (asked 2026-12-09)
The owner reported that polygon drawing on the second screen (mockup `02-map.jpg`, route `/explore`) does not work. Finding: it was never built. The "Draw or adjust" card is a static SVG, and a map click drops a fixed square (`MapExplorePage.tsx` `map.on("click")`). The selection model downstream is a bbox (`Bbox`, `placeSelection`, discovery, AOI validate). Waiting on the owner's choice: polygon drawing, rectangle drag, or hide the card.

## Active task: M06 close-out
Next: the remaining M06 items from approval §8:
- detectability;
- capability limitations;
- human-identified limitations kept separate (these already exist as texts and panels; check them against §8);
- then the M06 section in `M03_M07_OBSERVATION_REPORT.md`;
- then M07.

Open scientific items: expert validation of `s2-l2a-missingness/1` and `s2-l2a-temporal/1` thresholds; T27 teach-back with participants.

## Open items
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`, scientific reviewer for M05.
- Clean-clone `make ci-local` at the batch's final HEAD.

## Dev stack
- The API container has no source mount. After API changes, run `docker compose -p infra -f infra/docker-compose.yml up -d --quiet-pull --build api`.
- Vite at http://localhost:5173.

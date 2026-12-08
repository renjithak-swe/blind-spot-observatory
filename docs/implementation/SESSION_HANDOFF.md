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
- Foundation, M03, M04 and **M05 verified locally**; report sections are in `M03_M07_OBSERVATION_REPORT.md`.
- M05 (D-M05-1..4):
  - `sentinel2_ndvi 2.0.0`: declared calibration, polygon + SCL masks, area statistics;
  - server compatibility rule + `ndvi_difference 1.0.0` over staged products;
  - replay with pinned inputs;
  - stale object sweep;
  - processing panel mounted in the Map tab, with a real UI journey.
- The M05 release condition (scientific reviewer) is open; it is a reviewer action, not engineering.

## Done since: M05-S5 (D-M05-6)
Comparison experience in the Map tab: compare form with the server verdict, replay button, synchronized side-by-side maps, pixel inspection endpoint, retried shed tiles.

## Active task: M06 Blind Spot Explorer: S1 done (D-M06-1), S2 next
Done: `missingness 1.0.0` (six exclusive classes, fractional weights, closure enforced, footprint from the acquisition, no evidence created, replayable) and the Missing Map (map + table, method, limits, detectability and capability texts) in Blind Spots.
Next, S2, **temporal availability** (approval §8): per investigation, from discovery results plus registered scenes and their assessments:
- available acquisitions;
- unusable observations (an assessment with valid share ≈ 0);
- missing opportunities: a gap longer than the nominal revisit, labelled "expected under the nominal cadence, not confirmed";
- incomplete searches (`outcome: truncated`);
- provider failures.
Never present confirmed absence (T02). Cap the scenes per assessment run.
Then: an M06 report section; then M07.
Owner and reviewer items: expert validation of the policy thresholds; expert-reviewed limitation examples (none fabricated); T27 teach-back with real participants.

## Open items
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`, scientific reviewer for M05.
- Clean-clone `make ci-local` at the batch's final HEAD.

## Dev stack
- `docker compose -p infra -f infra/docker-compose.yml -f <scratch>/dev-noport.yml --profile storage --profile tiler up -d --quiet-pull --build api worker tiler` (migration 0028).
- Vite at http://localhost:5173.
- `make storage-check` (about 3–4 min): the real chain incl. NDVI 2.0.0, difference, replays, sweep, preview, T22.

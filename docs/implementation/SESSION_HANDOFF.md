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

## Active task: M05-S5, Comparison Studio / Many Eyes Lens (approval §7 "User experience"), then M06
Synchronized views, layer and observation selection, independent legends, comparison controls (start a difference or a replay from the compatibility verdict), opacity, pixel inspection, area summaries, method details, provenance, limitations. Decide on shed-tile retry vs concurrency first.

## After that: M06, Blind Spot Explorer (approval §8; DoD in BSO_Module_Definition_of_Done.md; tests T02, T06, T24, T27, T33)
Read the ROADMAP rows for T06, T24 and T27 first. Plan:
1. **Spatial missingness** (worker, deterministic). Six exclusive classes: outside footprint › nodata › obscured (SCL 3, 8, 9, 10) › invalid-for-method (e.g. negative reflectance, zero denominator, SCL 1, 11 per profile) › valid › unknown.
   - Precedence is to be documented.
   - Denominator: the AOI polygon area. Areas must sum to the AOI within tolerance.
   - It can reuse `ndvi_method.ndvi_with_masks` reasons, but must make them exclusive.
   - Footprint from the acquisition geometry.
   - Versioned QA policy.
   - Persist the assessment: method, denominator, scope, evidence version, mask asset (a manifest + raster through the job pipeline, an op such as `missingness 1.0.0`, which creates no evidence or its own kind; decide).
2. **Temporal availability** from discovery: available / unusable / missing opportunity / incomplete search (`outcome: truncated`) / provider failure. Never report confirmed absence.
3. **Detectability and capability** texts: nominal grid ≠ effective resolution; NDVI is not every condition; no probabilities.
4. **Missing Map UI:** a map with an accessible textual alternative; contributed limitations stay separate (existing limitations module).
- M06 also needs, from M05: a UI to start a difference or a replay (Comparison Studio), "not validated" in the evidence list, and a retry or concurrency decision for shed tiles (dual maps double the load).

## Open items
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`, scientific reviewer for M05.
- Clean-clone `make ci-local` at the batch's final HEAD.

## Dev stack
- `docker compose -p infra -f infra/docker-compose.yml -f <scratch>/dev-noport.yml --profile storage --profile tiler up -d --quiet-pull --build api worker tiler` (migration 0028).
- Vite at http://localhost:5173.
- `make storage-check` (about 3–4 min): the real chain incl. NDVI 2.0.0, difference, replays, sweep, preview, T22.

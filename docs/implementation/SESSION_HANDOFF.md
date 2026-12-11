# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-10 · **Branch:** `100x/bso-product-design` · **HEAD:** see `git log -1`

## Latest: CI/CD (D-CI-1, `CI_CD.md`), branch `100x/bso-cicd`
Green locally: ratchet, API 533 + worker 98, compose-check, dep-audit, image-scan (0 CRITICAL), smoke. Owner ran `make secret-scan` (clean) and `make lint-workflows` (one low zizmor note, now ignored inline; re-run pending). **Not run:** web checks (no web code changed), `make ci-local`, GitHub. **Next:** owner re-runs `make lint-workflows`, then pushes; porting to `main` is separate (`main` is red for the same two reasons).

## Standing approval: read first
- `M03_M07_BATCH_APPROVAL.md` (D-B-0) plus **§17 amendment (D-VS-1)**.
- Every user-facing slice ships backend and UI together, per MASTER_IMPLEMENTATION_GUIDE **G17**.
- No push, no deploy, no real participant data, no M08+. No routine approval requests.

## Screens built: `docs/product/original-mockups/` (update every slice)
| Mockup | Screen | Route in the app | Status | Last slice |
|---|---|---|---|---|
| (01 landing; no file) | Landing | `/` | search + explore work; 01-03 unanswered questions (needs M14) and 01-04 How BSO works not built | audit A |
| `02-map.jpg` | Map and Area Selection | `/map` | **built and verified**: search, click, mouse/touch drag, coordinate editor (bounds/radius, resize), observation period, footprints layer, honest sources, phone layout. Polygon drawing + resize handles (D-UX-2, reverses D-M03-5) | **B (D-M03-6)** |
| `03-observatory.jpg` | Place Observatory | `/explore/place` (also `/explore/compare` until slice D) | **built (slice C)**: honest discovery states, sources, ribbon + table, quicklook card, candidate passport, explicit save. Live passport check done 2026-12-09 **D-AN-1:** insights and uncertainty from the newest scenes. | D-AN-1 |
| `03a-comparison.jpg` | Comparison Studio / Many Eyes Lens | `/explore/compare` | **built (slice D)**: A/B metadata + quicklooks + passports, timeline, quantitative disabled with reason, explicit save. Quantitative tools remain in the investigation Map tab **D-AN-1:** analysis column, area rings, pair table, overlay, clearer-date search. | D-AN-1 |
| `04-blindspot.jpg` | Blind Spot Explorer | investigation → Blind Spots tab | **built (slice E)**: Coverage / Uncertainty / Observation gaps views, why / might-be-missing / observe-better panels; no confidence rings by design (D-M06-3) **D-AN-1:** "What next?" panel; also works for a guest. | D-AN-1 |
| `05-redesign-storyboard.jpg`, `11-explorer.jpg` | Many Ways of Knowing + Question Lab (storyboard 05, Question Lab 11) | investigation → Perspectives tab, top panel | **built (slice F)**: question + optional requirements saved as a new version, six deterministic groups, registry version shown, no AI (D-M07-1) **D-AN-1:** what the scenes cannot tell, in "What remains unanswered?". | D-AN-1 |
| `06-gateway.jpg`, `07`–`10`, `12`–`16` | Perspectives, roles, proposals, collective, governance, living investigation, atlas | various / none | outside M03–M07 | — |
| `16-atlas.jpg` | Unanswered Atlas | `/atlas` | shell only, no data (D-NAV-1) | D-NAV-1 |

## Vertical-slice plan (D-VS-1); update the status as each slice lands
| Slice | Scope | Status |
|---|---|---|
| A | Rule persisted + audit of Screens 01–03a in `COMPONENT_TRACEABILITY.csv` impl_* columns | done |
| B ✅ (D-M03-6) | Screen 02 `/map`: coordinate N/S/E/W + centre/radius editor (keyboard, resize, inline errors, no silent repair), touch drag, time window (02-05, ≤365 d guest), honest source list (no fake dots), Layers button, place bbox labelled as "bounding box of <place>" → user-defined area after edits, explicit confirm → Screen 03 | done |
| C ✅ | Screen 03 Place Observatory: own route, identifiable; complete discovery (no truncation hidden, failure ≠ no scenes), not-configured sources, selectable ribbon + table, quicklook preview labelled, candidate Sensor Passport (inspect + build_passport, "not registered"), Key Insights without scene-cloud area claims, links to compare / blind spots / ways of knowing, explicit save | done (live passport check done 2026-12-09) |
| D ✅ | Screen 03a Comparison Studio: from 03 with two candidates; guest read-only (A/B metadata, quantitative disabled with reason + handoff); signed-in keyed by investigation id, reusing ProcessingPanel/ComparisonMapView, opacity, legends, verdict, difference, coverage, pixel, method, provenance, replay; no auto-save/registration | done (D-M05-7) |
| E ✅ | M06 Screen 04 Blind Spot Explorer structure (Coverage / Uncertainty / Observation gaps; why / what might be missing / how to observe better), detectability, capability, human limitations separate | done (D-M06-3) |
| F ✅ | M07 Screen 05 Many Ways of Knowing + Question Lab: capability registry + deterministic recommendations with UI | done (D-M07-1) |
| G ✅ | Mobile pass, final observation report, traceability refresh | done (D-VS-2): phone-width e2e for Screens 03a/04/05, report M06+M07, traceability rows 03A/04/05/11 |

## Latest: rail destinations, Stewardship link, atlas shell (D-NAV-1)
`/atlas` (mockup 16) is a layout with no data; `/review/governance` (mockup 14) reached from the new Stewardship item. Not on `main`, not pushed. Next stays slice B (HLS).

## Earlier: observation analysis slice A built (D-AN-1)
Commits 9d23fe1, 968d087, 4e3de1a and the one after. Review fixes pass tests but were not re-reviewed.
Next: slice B (HLS) in `OBSERVATION_ANALYSIS_PLAN.md`. Not on `main`, not pushed.
Open: `places.spec.ts` unknown-landmark test is flaky; not checked whether it predates this slice.

## Latest: scene coverage in the Blind Spot Explorer, one-press NDVI (D-UX-5)
Screen 04 (`/explore/blind-spots` and `/investigations/:id/blind-spots`) computes coverage of the ticked scenes. One-press NDVI ran live (both jobs succeeded). Not on `main`, not pushed.

## Earlier: Landsat NDVI (D-SRC-5) after Sentinel-1 radar (D-SRC-4)
Both requested slices are done; nothing else is approved. Not on `main`, not pushed. Local stack note: start `storage` and `tiler` too before running jobs.

## Earlier: area pictures in the Comparison Studio (D-SRC-3), Landsat compare (D-UX-4)
Open: Planetary Computer terms unverified; Landsat NDVI not started; Sentinel-1 not started. Not on `main`.

## Earlier: Observation Timeline and Landsat selection (D-UX-3)
Mockup 03 → `/explore` Place Observatory → timeline with source filters done; non-connected sources disabled. Next: Sentinel-1 search. Not on `main`.

## Earlier: terrain context (D-SRC-2) after Landsat search (D-SRC-1)
Next: Sentinel-1 radar. Neither is on `main`.

## Earlier: Landsat search (D-SRC-1)
Done on this branch, not on `main`. Next sources: Copernicus DEM, then Sentinel-1 (check asset access first: free to search is not free to read). 

## Earlier: security fixes D-SEC-1 (audit run-1 partial; open items in DECISION_LOG D-SEC-1)
Committed on this branch; pushing is the owner's job (the guard blocks it for the agent). Not ported to `main`.

## Earlier (D-UX-1, D-UX-2; committed)
UI batch from the owner: README prod section removed; place-search fallback (`matched_query`); 25 km no longer a default (about 4.4 km square); 5-day default period; area-visibility prompt; NDVI/Radar "not live" dialog; compare 2–8; landing hero; polygon draw + handles (`shared/map/areaGeometry.ts`). Verified: API 496, worker 96, unit 18, e2e 87, typecheck/build 0. **Gotcha:** serving the web on 4173 needs the API started with `PUBLIC_BASE_URL=http://localhost:4173`, else handoff returns `Origin check failed`. Kill any stale `vite preview` on 4173 by PID before Playwright. **Next:** owner decides commit; whether to port to `main` (scrubbed reviewer branch); no push.

## Resume here: M08–M12 built; live verification pending (approval `M08_M12_BATCH_APPROVAL.md`, G17–G19)
**Done (local commits, last: docs commit after 57c83ad):** Phase A; M08-S1/S2 (0031, 0032); M09-S1 Screen 14 (0033); M10 Screens 06-10; M11 Screens 12/12A-C (0034); M12 Screen 13 (0035); imagery; report `M08_M12_PARTICIPATION_REPORT.md`. API 493 + worker 96 passed; web e2e 78 passed; typecheck/build/check-assets exit 0.
**Exact next actions:** (1 and 2 done: live journeys pass; Screens 06-14 compared by eye, gaps recorded in the participation report, not closed; Screen 11 needs a fresh screenshot with the next live run.) 3. Independent product review ("silently simplified?") and `make ci-local` on a clean checkout. Docker: code-only rebuild is `docker compose -f infra/docker-compose.yml build api && ... up -d`; rebuild the worker only when `uv.lock` or `worker/` changes.
**Mockup → route → status:** 01 `/` built · 02 `/map` built · 03 `/explore/place` built · 03a `/explore/compare` built · 04 `/explore/blind-spots` built · 05 `/explore/ways-of-knowing` built · 06 `/perspectives` built · 07-10 `/perspectives/{field-notebook,research-studio,beyond-the-visible,living-systems}` built (parts stated unavailable) · 11 `/explore/question-lab` built · 12 `/proposals`, `/proposals/new`, `/proposals/:id` built · 13 `/investigations/:id/perspectives` built (Spatial View unavailable) · 14 `/review*` built (appeals/policies stated not established) · 15, 16 out of scope (M14).
**Gotchas:** API image rebuild ~40 min cold (nohup, never kill). Test DB: `make test-db-down test-db-up` (wait out a first connection reset, re-run `make test-db-up`), then `make test`. Web e2e: `npx playwright test --workers=2`. Do not run `ruff --fix` on tests (rewrites unrelated files).

## Open items
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`, scientific reviewer for M05, expert thresholds for M06 policies.
- Clean-clone `make ci-local` at the batch's final HEAD.

## Dev stack
- The API container has no source mount. After API changes, run `docker compose -p infra -f infra/docker-compose.yml up -d --quiet-pull --build api`.
- Vite at http://localhost:5173.
- Slow link: `apps/api/Dockerfile` sets `UV_HTTP_TIMEOUT=300` after the pip layer (host env vars do not reach `RUN`). `migrate` shares the Dockerfile; apply with `docker compose -p infra -f infra/docker-compose.yml run --rm --no-deps migrate`.

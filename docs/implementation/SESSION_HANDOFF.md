# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-09 · **Branch:** `100x/bso-product-design` · **HEAD:** see `git log -1`

## Standing approval: read first
- `M03_M07_BATCH_APPROVAL.md` (D-B-0) plus **§17 amendment (D-VS-1)**.
- Every user-facing slice ships backend and UI together, per MASTER_IMPLEMENTATION_GUIDE **G17**.
- No push, no deploy, no real participant data, no M08+. No routine approval requests.

## Screens built: `docs/product/original-mockups/` (update every slice)
| Mockup | Screen | Route in the app | Status | Last slice |
|---|---|---|---|---|
| (01 landing; no file) | Landing | `/` | search + explore work; 01-03 unanswered questions (needs M14) and 01-04 How BSO works not built | audit A |
| `02-map.jpg` | Map and Area Selection | `/map` | **built and verified**: search, click, mouse/touch drag, coordinate editor (bounds/radius, resize), observation period, footprints layer, honest sources, phone layout. No polygon drawing (owner, D-M03-5) | **B (D-M03-6)** |
| `03-observatory.jpg` | Place Observatory | `/explore/place` (also `/explore/compare` until slice D) | **built (slice C)**: honest discovery states, sources, ribbon + table, quicklook card, candidate passport, explicit save. Live passport check done 2026-12-09 | **C (D-M04-9)** |
| `03a-comparison.jpg` | Comparison Studio / Many Eyes Lens | `/explore/compare` | **built (slice D)**: A/B metadata + quicklooks + passports, timeline, quantitative disabled with reason, explicit save. Quantitative tools remain in the investigation Map tab | **D (D-M05-7)** |
| `04-blindspot.jpg` | Blind Spot Explorer | investigation → Blind Spots tab | **built (slice E)**: Coverage / Uncertainty / Observation gaps views, why / might-be-missing / observe-better panels; no confidence rings by design (D-M06-3) | **E (D-M06-3)** |
| `05-redesign-storyboard.jpg`, `11-explorer.jpg` | Many Ways of Knowing + Question Lab (storyboard 05, Question Lab 11) | investigation → Perspectives tab, top panel | **built (slice F)**: question + optional requirements saved as a new version, six deterministic groups, registry version shown, no AI (D-M07-1) | **F (D-M07-1)** |
| `06-gateway.jpg`, `07`–`10`, `12`–`16` | Perspectives, roles, proposals, collective, governance, living investigation, atlas | various / none | outside M03–M07 | — |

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

## Resume here: G18 Phase A in progress (D-B-1, D-B-2); approval `M08_M12_BATCH_APPROVAL.md`
**Done (local commits 85f6467, 1e1dba6 + this one):** G18, approval, `docs/product/SCREEN_NAVIGATION_CONTRACT.md`, Screens 04/05/11 as own routes (D-B-2), public ways-of-knowing endpoint, real-stack journey + screenshots (`docs/product/fidelity/phaseA/`), traceability rows 04/05/11 updated. Earlier "built" rows above for 04/05/11 are SUPERSEDED.
**Exact next actions, in order:**
1. Screen 03a: bring ProcessingPanel/ComparisonMapView analytics into `/explore/compare` (signed-in via saved investigation id), keep guest read-only. 2. Screen 03: replace hardcoded NOT_CONNECTED list with a public registry projection. 3. Screen 01: How BSO works (01-04). 4. Hero imagery decision for 04/05/11 (needs licence-cleared assets; owner). 5. Independent product review of Phase A (ask: silently simplified?). 6. Real-stack: signed-in save from 03/03a, Screen 04 on a saved AOI with a real missingness job, phone width on real data; `make ci-local` on a clean checkout; refresh M03–M07 report and PROJECT_STATE summary. 7. Then M08 (drafts, assets, consent).
**Gotchas:** API image rebuild on this slow link takes ~40 min (run detached with nohup; do not kill). Run API tests with `BSO_TEST_DB_PASSWORD=bso_test_only BSO_TEST_DATABASE_URL=postgresql+asyncpg://bso_test:bso_test_only@127.0.0.1:55432/bso_test uv run --frozen pytest` (stale recovery flag fixed by `make test-db-down test-db-up`). Playwright: use `--workers=2` (default parallelism flakes).

## Open items
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`, scientific reviewer for M05, expert thresholds for M06 policies.
- Clean-clone `make ci-local` at the batch's final HEAD.

## Dev stack
- The API container has no source mount. After API changes, run `docker compose -p infra -f infra/docker-compose.yml up -d --quiet-pull --build api`.
- Vite at http://localhost:5173.
- Slow link: `apps/api/Dockerfile` sets `UV_HTTP_TIMEOUT=300` after the pip layer (host env vars do not reach `RUN`). `migrate` shares the Dockerfile; apply with `docker compose -p infra -f infra/docker-compose.yml run --rm --no-deps migrate`.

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
| `03-observatory.jpg` | Place Observatory | `/explore/place` (also `/explore/compare` until slice D) | **built (slice C)**: honest discovery states, sources, ribbon + table, quicklook card, candidate passport, explicit save. Live passport check pending (API image rebuild failed) | **C (D-M04-9)** |
| `03a-comparison.jpg` | Comparison Studio / Many Eyes Lens | `/explore/compare` | **built (slice D)**: A/B metadata + quicklooks + passports, timeline, quantitative disabled with reason, explicit save. Quantitative tools remain in the investigation Map tab | **D (D-M05-7)** |
| `04-blindspot.jpg` | Blind Spot Explorer | investigation → Blind Spots tab | partial: Missing Map + Temporal availability sections; not the 04 layout | E |
| `05-redesign-storyboard.jpg` | storyboard (reference) | — | reference only | — |
| `06-gateway.jpg` … `16-atlas.jpg` | Perspectives, roles, proposals, collective, governance, living investigation, atlas | various / none | outside M03–M07 except Many Ways of Knowing (M07, slice F) | — |

## Vertical-slice plan (D-VS-1); update the status as each slice lands
| Slice | Scope | Status |
|---|---|---|
| A | Rule persisted + audit of Screens 01–03a in `COMPONENT_TRACEABILITY.csv` impl_* columns | done |
| B ✅ (D-M03-6) | Screen 02 `/map`: coordinate N/S/E/W + centre/radius editor (keyboard, resize, inline errors, no silent repair), touch drag, time window (02-05, ≤365 d guest), honest source list (no fake dots), Layers button, place bbox labelled as "bounding box of <place>" → user-defined area after edits, explicit confirm → Screen 03 | done |
| C ✅ | Screen 03 Place Observatory: own route, identifiable; complete discovery (no truncation hidden, failure ≠ no scenes), not-configured sources, selectable ribbon + table, quicklook preview labelled, candidate Sensor Passport (inspect + build_passport, "not registered"), Key Insights without scene-cloud area claims, links to compare / blind spots / ways of knowing, explicit save | done, except the live passport check |
| D ✅ | Screen 03a Comparison Studio: from 03 with two candidates; guest read-only (A/B metadata, quantitative disabled with reason + handoff); signed-in keyed by investigation id, reusing ProcessingPanel/ComparisonMapView, opacity, legends, verdict, difference, coverage, pixel, method, provenance, replay; no auto-save/registration | todo |
| E | M06 Screen 04 Blind Spot Explorer structure (Coverage / Uncertainty / Observation gaps; why / what might be missing / how to observe better), detectability, capability, human limitations separate | todo |
| F | M07 Screen 05 Many Ways of Knowing + Question Lab: capability registry + deterministic recommendations with UI | todo |
| G | Mobile pass, final observation report, traceability refresh | todo |

## Resume here: slice E (Screen 04 Blind Spot Explorer, `04-blindspot.jpg`)
Slice D is done (D-M05-7): typecheck + build exit 0; full e2e 50 passed. No API change, so API/worker suites were not re-run.
- **Blocked, owner/network:** API image rebuild fails (`uv sync` cannot reach files.pythonhosted.org; curl times out). Live candidate-passport check on `/explore/place` and `/explore/compare` therefore still pending. Retry: `docker compose -p infra -f infra/docker-compose.yml up -d --quiet-pull --build api`.
- Slice E: restructure the investigation Blind Spots tab to the 04 layout (Coverage / Uncertainty / Observation gaps; why / what might be missing / how to observe better); detectability, capability and human limitations kept separate. Start from `features/missingness/` and the Blind Spots tab in `InvestigationDetailPage.tsx`.
- Open minor items: quicklook "n/a" cause unchecked; phone list capped at 55vh; passport panel long.

## Open items
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`, scientific reviewer for M05, expert thresholds for M06 policies.
- Clean-clone `make ci-local` at the batch's final HEAD.

## Dev stack
- The API container has no source mount. After API changes, run `docker compose -p infra -f infra/docker-compose.yml up -d --quiet-pull --build api`.
- Vite at http://localhost:5173.

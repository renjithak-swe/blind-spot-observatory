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
| `03-observatory.jpg` | Place Observatory | `/explore/place` (also `/explore/compare` until slice D) | **in progress (slice C)**: backend candidate passport done; page renamed `PlaceObservatoryPage.tsx`; page body rewrite NOT started | C (partial) |
| `03a-comparison.jpg` | Comparison Studio / Many Eyes Lens | none yet (pieces in an investigation's Map tab) | not built as a screen | D |
| `04-blindspot.jpg` | Blind Spot Explorer | investigation → Blind Spots tab | partial: Missing Map + Temporal availability sections; not the 04 layout | E |
| `05-redesign-storyboard.jpg` | storyboard (reference) | — | reference only | — |
| `06-gateway.jpg` … `16-atlas.jpg` | Perspectives, roles, proposals, collective, governance, living investigation, atlas | various / none | outside M03–M07 except Many Ways of Knowing (M07, slice F) | — |

## Vertical-slice plan (D-VS-1); update the status as each slice lands
| Slice | Scope | Status |
|---|---|---|
| A | Rule persisted + audit of Screens 01–03a in `COMPONENT_TRACEABILITY.csv` impl_* columns | done |
| B ✅ (D-M03-6) | Screen 02 `/map`: coordinate N/S/E/W + centre/radius editor (keyboard, resize, inline errors, no silent repair), touch drag, time window (02-05, ≤365 d guest), honest source list (no fake dots), Layers button, place bbox labelled as "bounding box of <place>" → user-defined area after edits, explicit confirm → Screen 03 | done |
| C | Screen 03 Place Observatory: own route, identifiable; complete discovery (no truncation hidden, failure ≠ no scenes), not-configured sources, selectable ribbon + table, quicklook preview labelled, candidate Sensor Passport (inspect + build_passport, "not registered"), Key Insights without scene-cloud area claims, links to compare / blind spots / ways of knowing, explicit save | **in progress**: see 'Resume here' |
| D | Screen 03a Comparison Studio: from 03 with two candidates; guest read-only (A/B metadata, quantitative disabled with reason + handoff); signed-in keyed by investigation id, reusing ProcessingPanel/ComparisonMapView, opacity, legends, verdict, difference, coverage, pixel, method, provenance, replay; no auto-save/registration | todo |
| E | M06 Screen 04 Blind Spot Explorer structure (Coverage / Uncertainty / Observation gaps; why / what might be missing / how to observe better), detectability, capability, human limitations separate | todo |
| F | M07 Screen 05 Many Ways of Knowing + Question Lab: capability registry + deterministic recommendations with UI | todo |
| G | Mobile pass, final observation report, traceability refresh | todo |

## Resume here: slice C (Screen 03 Place Observatory, `03-observatory.jpg`)
Done in commit "wip(slice-c)":
- `POST /api/v1/discovery/passport`. It is public and rate-limited. It reuses `inspect` and `build_passport`, sets the registration fields to null with `provenance.registered=false`, and records the licence as REPORTED or UNKNOWN with a reason.
  - Test: `test_m04_discovery.py::test_candidate_passport_…`.
  - Route lists: added to the inventory in `test_m01_access.py` and to the exemptions in `test_p1c_auth.py`.
- Web:
  - `evidenceApi.candidatePassport`;
  - `SensorPassport.tsx` split into `PassportView` plus `CandidatePassport`, with "Registration: not registered" rows;
  - `ComparisonStudioPage.tsx` renamed to `features/explore/pages/PlaceObservatoryPage.tsx` (export `PlaceObservatoryPage`), served on `/explore/place` and `/explore/compare`.
- Verified: API 447 + worker 96; typecheck, build and 44 e2e pass.
- **The API container must be rebuilt before live checks** (no source mount).

Next: rewrite the body of `PlaceObservatoryPage.tsx`, keeping the Living Atlas look. Dead controls to replace: mode pills, Compare pill, the fullscreen/zoom/locate buttons (none has onClick), the timeline filter chips, the eye toggle.
1. Data and states:
   - Use `selection.window`, falling back to the last 12 months, and `maxItems: 100`.
   - Show loading, error ("discovery unavailable, not the same as no scenes"), no matches, and truncated ("at least N; results capped, narrow the period") as distinct states.
   - Group rows by `acquisition_key`; count unknown identities apart.
2. Left panel:
   - Title, origin note ("Bounding box of the searched place…" or "User-defined area"), area, period.
   - Source rows: Sentinel-2 L2A (Earth Search) with its count, plus Sentinel-1 radar, Landsat, Weather (ERA5) and Ground sensors marked **"not connected: not searched"** (03-01).
   - Acquisition rows: select one (aria-pressed); a "compare" checkbox allows at most 2.
3. Map:
   - AOI outline, and the selected scene's footprint.
   - A selected-observation card (03-03): approved quicklook from `thumbnailPolicy`, labelled "provider quicklook, whole scene, display only", with date and scene cloud cover marked "scene-wide, not this area".
   - Mode pill: True colour is the basemap, labelled "Esri, mixed dates, not evidence". NDVI is disabled ("computed in a saved investigation; sign in"). Radar is disabled ("no radar source connected").
   - Zoom in/out and "fit to area" buttons that work. Remove the fullscreen and locate buttons, or implement them.
4. Observation Ribbon (03-02):
   - One node per acquisition: keyboard-selectable buttons with aria-pressed.
   - A "Show as table" toggle with the text equivalent: date, platform, products, scene cloud (scene-wide), quicklook yes/no.
   - Replace the filter chips with an honest "Sentinel-2 only connected" note.
5. Right panel:
   - Key Insights (03-05), facts only: no cloud averaging, no "affects parts of this region".
   - Sensor Passport (03-04) of the selected observation via `<CandidatePassport>`.
   - Areas of Uncertainty: search completeness, sources not connected, scene cloud ≠ area coverage, 10 m nominal ≠ effective resolution.
   - Navigation:
     - "Compare observations" sets `PlaceSelection.compare` (add the field) and goes to `/explore/compare` (slice D). Disabled with a reason until two are chosen.
     - Blind Spot Explorer and Many Ways of Knowing need a saved investigation: an explicit "Save this area as an investigation" (signed in: `investigationsApi.create` + `setAoi`, AOI name = label) or the guest handoff. Never auto-save.
   - InvestigationDetailPage tabs: `blind-spots`, `interpretations`, `compare`, `map`, … It has no `?tab=` deep link yet. Add one if needed: tab from a query param (not geometry, so T31 holds).
6. Phone layout via `useNarrow()` (stacked).
7. Tests:
   - e2e: rework `maplibre.spec.ts`, `a11y.spec.ts` and `security.spec.ts` "place observatory" (keep their assertions).
   - New `observatory.spec.ts`: failure ≠ no scenes, truncation shown, not-connected sources, ribbon keyboard selection + table, candidate passport rendered, compare disabled until 2, save explicit.
   - Real UI desktop + 390×844 screenshots compared with `03-observatory.jpg`.
8. Docs: traceability rows 03-01…03-08, DECISION_LOG D-M04-7, PROJECT_STATE ledger, this handoff and its screens table. Then slice D.

## Known defects to fix (from the audit)
- Screen 03 (`/explore/compare`):
  - a failed discovery reads "No scenes found";
  - only 20 items are read, and the truncation is hidden;
  - scene cloud cover is averaged into an area claim;
  - the eye toggle is dead;
  - "Explore comparison" silently creates an investigation;
  - the links go to `/investigations`.

## Open items
- Owner actions, tracked only: Auth0 tenant, push / remote CI, Docker build-cache cleanup, rotation of the secrets in `apps/api/.env`, scientific reviewer for M05, expert thresholds for M06 policies.
- Clean-clone `make ci-local` at the batch's final HEAD.

## Dev stack
- The API container has no source mount. After API changes, run `docker compose -p infra -f infra/docker-compose.yml up -d --quiet-pull --build api`.
- Vite at http://localhost:5173.

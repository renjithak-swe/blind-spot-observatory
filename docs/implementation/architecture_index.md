# BSO architecture index

Read this at session start. Open only the rows for the current task. For Markdown sections, use `graphify section "<heading>"` instead of opening the whole file. A listed requirement is not an implemented one. Check status in PROJECT_STATE.md.

## Reference documents

| Reference | Purpose |
|---|---|
| [Architecture dossier](../architecture/BSO_Fellowship_Architecture_Updated.html) | Latest interactive architecture and decisions (HTML; open only if Markdown lacks it) |
| [Architecture specification](../architecture/ARCHITECTURE.md) | HLD, LLD, security, science and data design |
| [API contracts](../architecture/API_CONTRACTS.md) | Target operation contracts |
| [ADRs](../architecture/adr/README.md) | A01–A19 decisions; status mapping D-S1-9, updated D-F-7 |
| [Product components](../product/PRODUCT_COMPONENTS.md) | Screen requirements |
| [Component traceability](../product/COMPONENT_TRACEABILITY.csv) | UI/API/module mappings + `impl_*` implementation status per component (D-VS-1) |
| [Original mockups](../product/original-mockups/) | Approved screens 01–16 (02 map, 03 observatory, 03a comparison, 04 blind spot, …) |
| [Original feature traceability](../product/ORIGINAL_FEATURE_TRACEABILITY.csv) | Features preserved from original designs |
| [Interactive product](../product/BSO_Fellowship_Interactive.html) | Illustrative interaction reference |
| [Roadmap](ROADMAP.md) | Dependency order, acceptance tests T01–T36 |
| [Definition of Done](BSO_Module_Definition_of_Done.md) | Module completion contract |
| [Master guide](MASTER_IMPLEMENTATION_GUIDE.md) | Requirements digest G1–G17 (see map below); **G17 = mandatory vertical-slice delivery (D-VS-1)** |
| [Master prompt (verbatim)](MASTER_PROMPT_ORIGINAL.md) · [Reconciliation](MASTER_PROMPT_RECONCILIATION.md) | Source of G1–G16; conflicts R1–R12 |
| [Project state](PROJECT_STATE.md) · [Handoff](SESSION_HANDOFF.md) · [Decisions](DECISION_LOG.md) | Live memory |
| [M00 report](M00_REPORT.md) | Environment, baseline, DoD assessment, M01/M02 slice plan, commit lists |
| [M00 capability inventory](M00_CAPABILITY_INVENTORY.md) | Per-module status, gaps, defects C1, C4 (critical), C2, C3, H1–H6 (high), M1–M6 |

## Task → master guide section
| Task | Guide |
|---|---|
| Any slice: plan/review/document | G11, G12 |
| Science: calibration, comparison, blind spots, products | G7 |
| AuthN/Z, consent, withdrawal, spatial privacy, raster/tiles | G9 (+ A09, A10, A18, A19, A06) |
| AI features | G8 |
| UI work / any user-facing slice | G10, **G17** (+ PRODUCT_COMPONENTS, traceability CSVs, original mockups) |
| Architecture change / new dependency or infra | G5, G13 |
| Capability inventory / status wording | G4 |
| Test and verification commands | G16 |

## Module → docs → code

Source anchors come from ARCHITECTURE §3 ("Modules and code anchors") and were checked to exist on 2026-12-08. API source root: `apps/api/src/bso/`. Web: `apps/web/src/`. Worker: `worker/src/bso_worker/`.

| Module | ARCHITECTURE § | ADRs | API_CONTRACTS | Existing source | Existing tests | Acceptance |
|---|---|---|---|---|---|---|
| M00 baseline | §1, §3, §8, §10 | README | — | whole repo; `alembic/versions/` (head 0024) | all | T25, T27, T36 |
| M01 identity/disclosure | §6.1–6.3 | A09, A10, A18, A19 | §1 (auth ops), §2 Graph/story/withdrawal | `auth.py`, `policy.py` (deny-by-default predicates, `require_*`), `db/session.py` (`DbDep`), `modules/auth/router.py`, migrations 0020 (identity) and 0021 (version scoping), `scripts/check_legacy_quarantine.py` | `test_p1c_auth.py`, `test_m01_policy.py`, `test_m01_access.py` (route inventory, horizontal/vertical) | T09, T25, T31, T32 |
| M02 compute/ops ([S1 plan](M02-S1_PLAN.md), [S1A plan](M02-S1A_PLAN.md), [S1A notes](M02-S1A_SECURITY_NOTES.md)) | §4.1–4.2 | A07, A15 | §2 AO1/JB0 | `worker/.../{claim,queue}.py`, `.github/workflows/ci.yml`, `scripts/{lint_ratchet,check_public_assets,check_postgis,check_compose_prod}.py`, `scripts/ci_local.sh`, `.github/workflows/release.yml`, `.github/dependabot.yml`, `scripts/{ci_tool,smoke}.sh`, `infra/docker-compose.smoke.yml`, [CI_CD](CI_CD.md), `ci/lint-baseline.json`, `infra/` (dev, test, `docker-compose.prod.yml`, `prod.env.example`), `.dockerignore`, `apps/web/nginx.conf` ([S2B report](M02-S2B_INFRA_REPORT.md)) | `worker/tests/test_e04_claim.py` | T07, T08, T26 |
| M01-S4 OIDC BFF (Auth0) | §6.1 | A09, A19 | §1 auth ops | `oidc.py`, `sessions.py`, `auth.py` (`authenticate`, `optional_actor`, `oidc_actor`), `modules/auth/router.py` (login, callback, session, logout, dev-session), `manage.py disable-actor`, migration 0023; web `shared/api/{auth,client}.ts`, `shared/api/useSession.ts`; owner guide [AUTH0_SETUP](AUTH0_SETUP.md) | `test_m01_oidc.py`, `test_p1c_auth.py`, e2e `session.spec.ts` | D-F-1 |
| M02 recovery / backup | §10 | A03, A10 | — | `recovery.py` (gate, export, reconcile), `main.py` `recovery_gate`, worker `claim.py`, migration 0024, `scripts/backup.py`, [BACKUP_RESTORE](BACKUP_RESTORE.md) | `test_m02_recovery.py`, `test_e04_claim.py`, `backup.py drill` | D-F-2 |
| M02 storage/TiTiler hardening, image scan | §4.2 | A06, A15 | — | `infra/storage-init.sh` (scoped MinIO users), `infra/docker-compose.isolated.yml`, `scripts/storage_check.py`, `scripts/image_scan.py`, `ci/trivyignore.yaml`, `infra/db/Dockerfile` | `make storage-check`, `make image-scan` | D-F-3, D-F-4 |
| M04 provider notes / evidence classes | §4.3, §5 | A05 | — | [EO_PROVIDERS](EO_PROVIDERS.md), [EVIDENCE_CLASSIFICATION](EVIDENCE_CLASSIFICATION.md) | — | D-F-5, D-F-6 |
| M03 place/AOI | §4, §6.1 | A04, A08, A01 | §2 AO1; `POST /api/v1/places/search` (response adds `matched_query` when a shorter query was used, D-UX-1), `POST /api/v1/aoi/validate`, `/api/v1/handoff` (POST/GET/DELETE, `/claim`) | `admission.aoi_facts` (canonical AOI), `modules/places/`, `modules/aoi/`, `bso/handoff.py` + `modules/handoff/` (0026), web `features/handoff/HandoffPage.tsx`, `config.analysis_max_km2`, processing method limit; web `shared/api/{places,aoi}.ts`, `shared/map/placeSelection.ts`, `features/explore`, `features/discovery` | `test_m03_places.py`, `test_m03_aoi.py`, `test_m03_handoff.py`, `test_e02_catalogue.py`; e2e `places.spec.ts`, `stale.spec.ts` | T01, T30, T31 |
| M02 admission (S3) / SSRF (S4) | §4.1 | A07, A15 | §2 AO1 | `apps/api/src/bso/admission.py`, `alembic/versions/20261208_0022_job_admission.py`, `packages/domain/src/bso_domain/ssrf.py`, `worker/src/bso_worker/assets.py` | `test_m02_admission.py`, `test_m02_ssrf.py` | T07 |
| M02 raster (S4) / worker (S5) | §4.2–4.3 | A07, A15 | §2 JB0 | `processing/router.py` (`get_tile`, `cancel_job`), `apps/api/src/bso/main.py` (tiles no-store), `infra/docker-compose.yml` (`tiles` network), `worker/src/bso_worker/{jobs,claim,manifest,runner,errors,ops,queue}.py` | `test_m02_tiles.py`, `worker/tests/test_m02_s5_{reliability,ndvi_op}.py`, e2e `maplibre.spec.ts` | T07, T08 |
| M04 sources/passport | §4.3, §5.1 | A05, A06 | §2 OB1 | `modules/catalogue/{providers,stac_adapter,asset_check,ssrf}.py` (`_EndpointHostIO`: provider links held to the endpoint host), `domain.acquisition_key` (T03, one rule for discovery + registration; `bso.acquisition.identity_key`, migration 0027), `modules/evidence/` (passport: licence snapshot `evidence_version.source_licence` migration 0028, baseline, representation; web `features/evidence/components/SensorPassport.tsx`); web `features/explore/pages/ComparisonStudioPage.tsx` (Screen 03a, `/explore/compare`; reuses `SaveArea`/`CandidatePassport`), web ProcessingPanel in the Map tab (NDVI form, compare form with verdict, replay, manifest summary); ComparisonMapView (side by side, pixel inspection via `GET /processing-experiments/{id}/point/{lon}/{lat}`); `shared/map/tileProtocol.ts` (shed-tile retry); replay (`POST /processing-experiments/{id}/replay`, worker `ops.replay`, `RangeReader(expected_etag)`), `scripts/sweep_stale_products.py` (T07); API `processing/compatibility.py` (T05 rule; `GET /evidence-versions/{id}/compatibility/{other}`), worker `jobs._stage_products` + `ops.ndvi_difference`; worker `ndvi_method.py` (M05 calibration, masks, area stats) + `ops.sentinel2_ndvi_v2`; worker `ops.source_preview` (provider TCI clip; tiles rendered per operation, `processing/router._RENDER`), web `shared/map/basemap.ts`; worker `rangefile.py` (guarded AOI range reads, [RASTER_ACCESS_STUDY](RASTER_ACCESS_STUDY.md)) | `worker/tests/test_m04_rangefile.py`, `test_m04_discovery.py` (T02/T03, live-trace fixtures `fixtures/stac/live_20261209_*`), `test_e02`, `test_e03_evidence.py`, `worker/tests/test_e04_assets.py` | T02, T03, T22 |
| M05 calibration/compat | §5.2–5.3, §5.6 | A06, A17 | §2 CP0, Manifest | `worker/.../{ndvi,manifest,assets}.py`, `modules/processing/` | `test_e04_processing_api.py`, `worker/tests/test_e04_ndvi.py` | T04, T05, T33, T34 |
| M06 blind spots | §5.4–5.5 | A16 | §2 BL1/2 | `modules/limitations/`, `modules/comparison/`; web `features/missingness/BlindSpotExplorer.tsx` (Screen 04) | `test_e05_limitations.py`, `test_e06_comparison.py` | T06, T33 |
| M07 question pathways | §5.5 | A16, A17 | §2 CT1 | `modules/investigations/`, `modules/capabilities/` (`registry.json` + `registry.py`, `router.py`: `POST /investigations/{id}/questions`, `GET /investigations/{id}/ways-of-knowing`; migration 0029); web `features/questions/WaysOfKnowingPanel.tsx` | `test_e13_questions.py`, `test_m07_capabilities.py` | T15 |
| M08 contributions/uploads | §6.5 | A11, A10 | §2 DR3/CN1 | `modules/contributions/` (`drafts.py`: `POST /contribution-drafts`, `GET|PUT|DELETE /contributions/{id}/draft`, `/revisions`, `/consent/options`, `/disclosure-preview`, `/submit`, `GET /me/contribution-drafts`; assets: `POST|GET /contributions/{id}/assets`, `GET /contribution-assets/{id}/content`, `DELETE /contribution-assets/{id}`; `media.py` Pillow child-process sanitiser; migrations 0031, 0032), `modules/annotations/`; web `features/drafts/` (`DraftWorkspacePage`, `ConsentControls`, `AssetUploader`; routes `/investigations/:id/drafts[/:cid]`) | `test_e09_contributions.py`, `test_m08_drafts.py`, `test_m08_media.py`, e2e `drafts.spec.ts` | T11, T21, T35 |
| M09 governance/withdrawal | §6.3–6.4 | A18, A10 | §2 Graph/story/withdrawal | `modules/reviews/` (`router.py`; `dialogue.py`: `GET|POST /contributions/{id}/dialogue`, `POST /investigations/{id}/reviewer-assignments`, `DELETE /reviewer-assignments/{id}`, `GET /me/contributions`, `GET /review/queue`; migration 0033); web `features/reviews/ReviewGovernancePage.tsx` (Screen 14: `/review`, `/review/queue`, `/review/governance`, `/review/contributions/:cid`) | `test_e10_reviews.py`, `test_p1b_governance.py`, `test_m09_dialogue.py`, e2e `review-governance.spec.ts` | T10, T17, T18 |
| M10 role extensions | §11 | A11 | v2.1 supplementary | `modules/contributions/pathways.py` (strict per-pathway content); web `features/perspectives/` (`/perspectives`, `/perspectives/:slug[/:cid]`), shared `features/drafts/DraftSharePanel` | `test_m10_pathways.py`, e2e `pathways.spec.ts` | T12–T14 |
| M11 proposals | §11 | A18 | §1 | `modules/proposals/` (`collab.py`: `GET /proposals`, `POST|DELETE /proposals/{id}/join`, `GET|POST /proposals/{id}/discussion`; migration 0034); web `features/proposals/ProposalStudioPages.tsx` (`/proposals`, `/proposals/new`, `/proposals/:id`) | `test_e11_proposals.py`, `test_m11_collab.py`, e2e `proposals.spec.ts` | T16, T28 |
| M12 relationships | §7.2 | A17 | §2 Graph | `modules/provenance/` (migration 0010); `modules/contributions/constellation.py` (`GET /investigations/{id}/constellation`, `POST /contributions/{id}/relations`, `DELETE /contribution-relations/{id}`; migration 0035); web `features/constellation/` (`/investigations/:id/perspectives`) | `test_e12_provenance.py`, `test_m12_constellation.py`, e2e `constellation.spec.ts` | T19 |
| M13 publication | §7.2 | A13 | §2 SB1 | — | — | T29 |
| M14 atlas | §11 | A13, A10 | v2.1 | — | — | T23 |
| M15 optional AI | §7.1 | A12 | §2 AI1/AI2 | — | — | T20 |
| M16 pilot/ops | §9, §10 | A15, A14 | — | `infra/` | — | T26 |
| M17 extensions | — | A05 | — | — | — | — |

Test infra: `infra/docker-compose.test.yml`, `Makefile` (`test-db-up`, `test`, `test-db-down`; CI targets `migrate-roundtrip`, `ratchet`, `web-check`, `check-assets`, `ci-local`); pins `.python-version`, `.nvmrc`; agent credentials: [AGENT_CREDENTIAL_ISOLATION.md](AGENT_CREDENTIAL_ISOLATION.md), guards in `apps/api/tests/conftest.py` and `worker/tests/conftest.py`. Hooks: `.claude/settings.json`, `.claude/hooks/{guard_git,trim_docker}.py`. Auth aliases `ContributorDep`/`StewardDep` live in `auth.py`.
Cross-cutting: lifecycle tests `test_e08_lifecycle.py`; schema `test_e01_schema.py`; health `test_health.py`. Web API client: `shared/api/client.ts`. Web security (S1A): `features/discovery/thumbnailPolicy.ts` (thumbnail origins), `apps/web/scripts/check-html-sinks.mjs` (`make web-security`), `apps/web/tests/{unit,e2e}/` (`make web-e2e`, Playwright; needs `npx playwright install chromium`).

## Gotchas
- Test files are named after old epics (E01–E13, P1-B/C), not M-modules (DECISION_LOG Q-02).
- Project hooks load only when Claude Code is started in the repo root (Q-03).
- Packages have no build-system: run alembic with `PYTHONPATH=src` from `apps/api`, and worker tests with `PYTHONPATH=src` from `worker/`.
- Tests need `BSO_TEST_DATABASE_URL` (a `*_test` DB). Otherwise they exit 4 by design.
| M06 spatial missingness / Missing Map | worker `missingness.py`, `ops.missingness_raster`/`missingness` (op `missingness 1.0.0`, policy `s2-l2a-missingness/1`), `manifest.NON_EVIDENCE_OPERATIONS`; API `_OPERATIONS`/`_RENDER` (categorical colormap); web `features/missingness/MissingMap.tsx` (Blind Spots tab); tests `worker/tests/test_m06_missingness.py`, e2e `missing-map.spec.ts`; D-M06-1 |
| M06 temporal availability | API `modules/blindspots/{temporal,router}.py` (`POST /api/v1/investigations/{id}/temporal-availability`, policy `s2-l2a-temporal/1`); web `features/missingness/TemporalAvailability.tsx` (Blind Spots tab); tests `test_m06_temporal.py`, e2e `temporal.spec.ts`; D-M06-2 |

- Terrain context: `apps/api/src/bso/modules/terrain/router.py` (`POST /api/v1/terrain/summary`), card `apps/web/src/features/explore/components/TerrainSummary.tsx` (D-SRC-2).
- Left rail and atlas shell (D-NAV-1): `shared/components/rail.tsx`, `features/atlas/AtlasPage.tsx`; test `tests/e2e/rail.spec.ts`.
- Observation analysis (D-AN-1): `blindspots/analysis.py` (pairs, findings, unanswered), web `features/missingness/{Analysis,Unanswered}.tsx`, `shared/theme.ts`; test `apps/api/tests/test_analysis.py`.
- Coverage of ticked scenes (D-UX-5): `apps/api/src/bso/modules/blindspots/coverage.py` (`POST /api/v1/coverage`), `packages/domain/src/bso_domain/quality.py`, `apps/web/src/features/missingness/SceneCoverage.tsx`; test `apps/api/tests/test_coverage.py`.
- Scene area pictures: `apps/api/src/bso/modules/sceneview/router.py` (`POST /api/v1/scene-views`), `apps/web/src/features/explore/components/AreaPicture.tsx` (D-SRC-3).
- Landsat NDVI: `worker/src/bso_worker/ops.py` (`landsat_ndvi`), signed reads in `rangefile.py` (`query`) (D-SRC-5).

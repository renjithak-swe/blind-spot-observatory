# M00 capability inventory (M00–M17)

**Baseline:** `88389aa` on `100x/bso-product-design`, audited 2026-12-08. Each requirement comes from the DoD ("What must work"). Status values:
- **verified:** tests ran and exited 0, *and* the behaviour matches the DoD.
- **partial:** some code exists and some tests pass, but the DoD is not met.
- **missing:** no implementation.
- **unsafe:** the code exists and contradicts a DoD or security requirement.

Statuses map to the MP§4 classes (Guide G4): verified → implemented & verified; partial → partially implemented; missing → missing; unsafe → inconsistent with target architecture. Science-dependent rows (M05, M06) also carry *requires scientific validation*. Participant/governance rows (M08–M14) also carry *requires collaborative/governance decision*.
A router, table or screen existing does **not** make a capability verified. "Tests" means the suites that ran on 2026-12-08: API 144 passed, worker 23 passed, both against the isolated `bso_test` DB (PROJECT_STATE test ledger). Those tests check the current E-epic behaviour, not the M-module DoD. Defect IDs (C/H/M) refer to §Defects.

| Module | Status | Source | Tests (ran, exit 0) | Gaps vs DoD | Security / science risk | Required change | Needs | DoD |
|---|---|---|---|---|---|---|---|---|
| M00 baseline | partial | whole repo | full suite | docs untracked; master prompt pending (Q-01); pilot question (Q-06) | — | commit docs, merge prompt | owner | §DoD assessment |
| M01 identity/disclosure | **unsafe** | `auth.py` (static demo users, JWT HS256); `modules/auth/router.py` | `test_p1c_auth.py` | No OIDC/BFF, actor/membership, ownership, consent registry, RLS or quarantine. **All GETs open.** No 404 indistinguishability | C1, H1, H2 | ADR + threat model; ownership schema (0020); central policy; authz on reads | M00 | not met |
| M02 compute/ops | partial | `worker/.../{claim,queue}.py`; `.github/workflows/ci.yml`; `infra/` | `worker/tests/test_e04_claim.py` | CI never ran and would fail at install (H3); no worker CI job; no quotas or admission before I/O; no fencing tokens (T07), restore drill or resource profiles | H3, H6, C4 | CI green; admission + quota; lease fencing | M00 | not met |
| M03 place/AOI | partial | web `features/explore/pages/MapExplorePage.tsx`, `shared/map/AoiPicker`; `modules/catalogue/router.py` | `test_e02_catalogue.py` | No place broker, canonical AOI, area eligibility (T01) or memory-first handoff; keyboard AOI unverified (T24) | H6 | broker + area rules | M01, M02 | not met |
| M04 sources/passport | partial | `modules/catalogue/{providers,stac_adapter,asset_check}.py`, `bso_domain/ssrf.py`, `modules/evidence/{passport,registration}.py` | `test_e02`, `test_e03_evidence.py`, `worker/tests/test_e04_assets.py` | No snapshot identities/grouping (T03); tiles served by direct browser→TiTiler; no internal tile resolver | C3; SSRF DNS-check→connect rebind window (M1) | internal tile proxy, pinned tiler, source identity model | M03, M02 | not met |
| M05 calibration/compat | partial | `worker/.../{ndvi,manifest,assets}.py`, `modules/processing/{router,fingerprint}.py` | `worker/tests/test_e04_ndvi.py`, `test_e04_processing_api.py` | Offset chosen by a baseline flag, not a calibration adapter from metadata; no SCL/QA mask, native grid policy, CP0 gate or golden raster fixture | H5 (science: possible double offset, T04) | calibration adapter + golden fixtures | M04 | not met |
| M06 blind spots | missing | `modules/limitations/router.py` holds **manual** limitation records only | `test_e05_limitations.py` | No deterministic engine, 6-state partition, SCL 20 m→10 m or completeness (T06, T33) | science: none can be claimed yet | engine design + ADR | M05 | not met |
| M07 question pathways | partial | `modules/investigations/router.py`; web `features/investigations` | `test_e13_questions.py` | No capability registry or deterministic recommendations (T15) | — | registry | M06 | not met |
| M08 contributions/uploads | partial | `modules/contributions/router.py`, `modules/annotations/router.py` | `test_e09_contributions.py` | Untyped drafts, no ownership; no upload/sanitiser (none exists: correct for now) | H2 | typed drafts, ownership | M01, M07 | not met |
| M09 governance/withdrawal | **unsafe** | `modules/reviews/router.py` | `test_e10_reviews.py`, `test_p1b_governance.py` | `reviewer_role` taken from the request body (T17); no assignment or self-review check; withdrawn contributions still readable via `GET /contributions/{id}`; no outbox | C1, C2 | role from token, assignment table, read gate | M08, M01 | not met |
| M10 role extensions | missing | — | — | scientist/artist/ecology tools absent | — | — | M08, M09 | not met |
| M11 proposals | partial | `modules/proposals/router.py`; web `features/proposals` | `test_e11_proposals.py` | No participation request/offer/withdraw flow (T16) | H2 | membership workflow | M07, M09 | not met |
| M12 relationships | partial | `modules/provenance/router.py` (migration 0010 `domain_relationship`) | `test_e12_provenance.py` | No typed/versioned relation assertions; edges not filtered by visibility (T19) | C1 (edge leak) | visibility-filtered edges | M09–M11 | not met |
| M13 publication | missing | — | — | — | — | — | M12 | not met |
| M14 atlas | missing | — | — | — | — | — | M13 | not met |
| M15 optional AI | missing (correct: optional) | no LLM code found | — | — | — | — | M08 | n/a |
| M16 pilot/ops | missing | `infra/docker-compose.yml` (dev only) | — | no deploy, restore drill or evaluation | — | — | M09+ | not met |
| M17 extensions | missing | — | — | — | — | — | evidence of need | n/a |

Not yet mapped: individual rows of `COMPONENT_TRACEABILITY.csv` / `ORIGINAL_FEATURE_TRACEABILITY.csv`. Map them per module as each module starts, not in M00.

## Defects

| ID | Sev | Defect | Evidence | Module |
|---|---|---|---|---|
| C1 | critical | Every GET is unauthenticated, with no ownership or visibility filter. Any caller can read any contribution, including withdrawn ones by direct id | AST scan of all routers 2026-12-08; `contributions/router.py` GET-by-id has no status filter (the list query filters `WITHDRAWN`) | M01/M09 |
| C2 | high (judge: steward-only endpoint) | Review role label is client-supplied (`body.reviewer_role`); any steward can record any role, and no assignment check exists | `reviews/router.py:56,161-167` | M09 |
| C3 | high (judge: localhost-bound) | The browser calls TiTiler directly (`ComparisonMapView.tsx:10-13`; `cogUri` comes from manifest data). The tiler's generic `/cog` endpoint fetches any `url=` for any local caller, a web page in the same browser included. Image `titiler:latest` unpinned, bound to `127.0.0.1:8080`, no egress allowlist. Blocks any deployment, not local dev | compose `tiler:`; T22 | M04 |
| C4 | critical (advisory) / not exploitable now | `maplibre-gl` 4.7.1 < 5.24.1 (GHSA-jrc7-96c5-q579, untrusted attribution HTML). The app's attributions are all hard-coded. Required before deployment | `npm audit`; advisory text; D-M00-14 | M02-S2A |
| C5 | critical | Stored XSS: contributor `description` (free text) and other properties go unescaped into `maplibregl.Popup().setHTML` | `apps/web/src/shared/map/InvestigationMap.tsx:145` | M02-S2A (proposed) **Status 2026-12-08: fixed locally in M02-S1A (`64cbd36`); browser regression + AST guard in CI.** |
| H1 | high | Default credentials in code (`steward123`, `contributor123`) and default object-store keys in `config.py` | `apps/api/src/bso/config.py` | M01 |
| H2 | high | Contributors can add consent, request withdrawal or link evidence on **any** contribution (no ownership) | write-endpoint AST scan | M01 |
| H3 | high | CI: `uv sync --package bso-api` installs no ruff/mypy/pytest (dev extras), so CI fails at Lint. Never ran (triggers: push to `main`, PRs; `gh run list` empty). No worker job. Source has ruff 36 errors and mypy 86 | scratch venv reproduction; ledger | M02 |
| H4 | high | Tracked web code needs untracked `apps/web/public/` (fonts, `city-thumbnail.jpg`), so a fresh clone is broken | `index.css:7-31`, `MapExplorePage.tsx:488` | packaging (Q-05) |
| H5 | high | NDVI offset picked by a boolean baseline flag; no metadata-driven calibration or cloud/SCL mask | `worker/src/bso_worker/ndvi.py:3-53` | M05 |
| H6 | high | `POST /search` (catalogue) is unauthenticated with no quota; it triggers upstream STAC calls | AST scan | M02/M03 |
| H7 | high | Placeholder content presented as real: a static `city-thumbnail.jpg` is shown as the "Area preview" / "Place" image for any selected place (MP§10) | `MapExplorePage.tsx:488,576`; `WelcomePage.tsx:82` | M03 |
| M1 | medium | SSRF guard resolves DNS, then the HTTP client resolves again (rebind window) | `bso_domain/ssrf.py:64-70` | M04 |
| M2 | medium | vite ≤6.4.3 / esbuild ≤0.24.2 dev-server advisories (dev only) | `npm audit` | M02 |
| M3 | medium | Packages have no build-system; imports rely on `PYTHONPATH`/pytest `pythonpath` (Dockerfiles set it) | `pyproject.toml` ×3 | M02 |
| M5 | medium | Test guard limits: `pytest --noconftest` skips it, and app settings still default to the dev DB URL. Fix in M02 by removing the dev default from `config.py` (app change; needs approval) | conftests, `config.py` | M02 |
| M6 | medium | `guard_git` covers Bash plus writes inside `.git/`. It is a denylist: an interpreter one-liner can evade it, and the agent can edit `.claude/` itself | `.claude/settings.json` | process |
| M4 | medium | Tests share one DB and depend on order and cleanup (worker conftest marks stale jobs FAILED). Isolated from dev now, but not per-test | conftests | M02 |

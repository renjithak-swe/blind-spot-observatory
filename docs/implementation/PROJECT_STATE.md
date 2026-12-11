# BSO project state — M00 ledger

**Status:** M00 engineering baseline **accepted by owner** (D-M00-10). The full DoD is not satisfied and M00 is **not** marked complete. Active: M02-S1 accepted by owner (engineering; remote CI + actionlint pending). **M02-S1A implemented locally** (C5 fixed; not pushed) → M03-S0 next per D-S1-3/slice plan, awaiting owner go. Update in place; never delete ledger rows. Last updated: 2026-12-08.
Capability matrix and defects: [M00_CAPABILITY_INVENTORY.md](M00_CAPABILITY_INVENTORY.md).

## Repository baseline (to populate in M00)

| Field | Value |
|---|---|
| Repository | renjithak-swe/blind-spot-observatory |
| Previously inspected commit | `88389aaa215ba658687bdde780659bd586a39aa4` (historical reference only) |
| Current branch / HEAD | `100x/bso-product-design` @ `84e43f6` + a docs fix-up (see `git log`), local only: ahead of origin (`88389aa`) by A, B and S1-1..5 + fix-up. GitHub repo is private (`isPrivate: true`, read 2026-12-08) |
| Working-tree status | Tracked tree clean after the S1 commits (2026-12-08). Untracked on purpose: `apps/web/.unverified-assets/city-thumbnail.jpg` (Q-14; moved out of `public/`, gitignored), screenshots, `.agents/`, `.impeccable/`, `challenge/`, `docs/fellowship-research/`, `skills-lock.json`, `.claude/` extras |
| Current migration head / applied revision | Latest file `20261201_0019_limitation_origin.py`; DB `infra-db-1` `alembic_version` = `0019` (read 2026-12-08). `alembic heads` = `0019 (head)`. Empty `bso_test` → head: 19 migrations, exit 0; downgrade base exit 0; re-upgrade exit 0; 35 tables in `bso`; PostGIS 3.4.3 |
| API / worker / web test results | API 144 passed, worker 23 passed, web typecheck + build exit 0; ruff/mypy fail on pre-existing source (see ledger) |
| Active module | M02-S1A done locally → next slice awaiting owner go |

## Implementation ledger

All statuses below mean **not assessed in this ledger**, not that the existing implementation is absent. Map actual code to the latest requirements during M00.

| Module | Dependencies | Engineering status | Evidence / blockers |
|---|---|---|---|
| M00 P0 | none | Engineering baseline accepted (D-M00-10); DoD partial; not complete | Inventory + ledger done. Open: Q-01, Q-05 commit, Q-06 (research blocker) |
| M01 P0 | M00 | Partial: identity, policy, ownership verified (S1–S3); OIDC BFF implemented, verified against a synthetic issuer (S4, D-F-1) | Open: real Auth0 tenant verification (owner), exports/aggregates, consent semantics. Foundation report §3 |
| M02 P0 | M00 | Partial: CI (local), admission, SSRF, internal tiler, worker, scoped storage, image scan, recovery gate and backup/restore — drill verified 0 failed (D-F-2..4, D-F-10, D-F-11, D-F-13) | Open: remote CI (owner push), resource benchmark. Foundation report §4 |
| M03 P0 | M01,M02 | Engineering verified locally (S1a–S3, D-M03-1..4); T24 partial (no contrast/screen-reader automation); release condition open (participants) | [M03_M07_OBSERVATION_REPORT.md](M03_M07_OBSERVATION_REPORT.md) §M03 |
| M04 P0 | M03,M02 | Engineering verified locally (S1–S4b, D-M04-1..6): T02, T03, raster study adopted, passport, source previews, T22 live | [M03_M07_OBSERVATION_REPORT.md](M03_M07_OBSERVATION_REPORT.md) M04; [RASTER_ACCESS_STUDY.md](RASTER_ACCESS_STUDY.md); open items for M05 in D-M04-6 |
| M05 P0 | M04,M02 | Engineering verified locally (S1–S5, D-M05-1..6); T33 edge weighting partial (to M06); reviewer release condition open | [M03_M07_OBSERVATION_REPORT.md](M03_M07_OBSERVATION_REPORT.md) M05 |
| M06 P0 | M05 | In progress: S1 spatial missingness + Missing Map (D-M06-1) and S2 temporal availability (D-M06-2) verified locally; M06 report section next | [M03_M07_OBSERVATION_REPORT.md](M03_M07_OBSERVATION_REPORT.md) M06 |
| M07 P0 | M06 | Engineering verified locally (slice F, D-M07-1): registry, six-group recommendations, question requirements, no AI; registry NOT_VALIDATED | [DECISION_LOG D-M07-1](DECISION_LOG.md); release condition (participants) open |
| M08 P0 | M01,M07 | Partial | See inventory |
| M09 P0 | M08,M01 | Unsafe (C1, C2) | See inventory |
| M10 P1 | M08,M09 | Missing | See inventory |
| M11 P0 basic/P1 | M07,M09 | Partial | See inventory |
| M12 P1 | M09,M10,M11 | Partial | See inventory |
| M13 P1 | M12,M09 | Missing | See inventory |
| M14 P1 | M13,M01 | Missing | See inventory |
| M15 optional P1 | M08,M07,M01 | Missing (optional) | See inventory |
| M16 P1 | M09 + enabled modules | Missing | See inventory |
| M17 P2 | evidence of need + relevant gates | Missing | See inventory |

## Product integration summary (D-VS-1; per-component detail in `docs/product/COMPONENT_TRACEABILITY.csv` impl_* columns)

Five dimensions per module (G17): infra · backend · frontend · integrated product · release.

| Module | Infra | Backend | Frontend | Integrated product | Release |
|---|---|---|---|---|---|
| M03 (Screens 01–02) | done | done | Screen 02 complete (D-M03-6); Screen 01: 01-03 unanswered questions (M14) and 01-04 How BSO works not built | Screen 02 verified; Screen 01 partial | blocked: participants |
| M04 (Screen 03) | done | done | Screen 03 rebuilt (slice C, D-M04-9): failure/capped/empty distinct, not-connected sources, ribbon + table, candidate passport, explicit save; live passport check pending API rebuild | verified in browser tests (mocked API); live passport pending | blocked: participants |
| M05 (Screen 03a) | done | done | `/explore/compare` Comparison Studio built (slice D, read-only; quantitative disabled with reason); processing tools remain in the investigation Map tab | partial | blocked: scientific reviewer |
| M06 (Screen 04) | done | S1, S2 done | Blind Spot Explorer in the Blind Spots tab (slice E, D-M06-3); no confidence rings by design | partial | blocked: expert thresholds |
| M07 (Screens 05, 11) | — | registry + recommendations + question requirements (D-M07-1) | Perspectives tab panel; AI help, related-question search deferred | verified with mocked API; not on the dev stack | blocked: expert review of registry |

## Test execution ledger

| 2026-12-11 / D-CI-1 (`100x/bso-cicd`) | `make ratchet`; `make test`; `make compose-check`; `make dep-audit`; `make image-scan`; `make smoke` | 0 each | API 533, worker 98; 0 CRITICAL; built images answer | owner ran `make secret-scan` (0) and `make lint-workflows` (zizmor 1 low, since ignored; re-run pending); nothing run on GitHub |

| 2026-12-09 / D-VS-3 fix `3c869dc` | `npm run test:unit`; `npm run typecheck`; `npx playwright test observatory security comparison` (apps/web) | 0; 0; 0 | unit 12 passed (new: thumbnail beats earlier overview); e2e 56 passed | none |

| 2026-12-09 / live stack | API image rebuilt (`docker compose -p infra -f infra/docker-compose.yml build api`, uv timeout ENV, `6718a47`); `run --rm --no-deps migrate`; api recreated | 0 | dev DB 0028 → 0029; `/health` 200; openapi lists `POST /investigations/{id}/questions` and `GET /investigations/{id}/ways-of-knowing` | none |

| 2026-12-09 / live browser (driver, real API + Earth Search) | Perspectives panel; `/map` → `/explore/place` (88 acquisitions) → two ticked → `/explore/compare` → candidate passport | 0 | panel + property select render from the real endpoint; passport read live ("not registered, nothing stored"); no HTTP/page errors. Found and fixed: every real quicklook was "unavailable" (GeoTIFF `overview` listed before JPEG `thumbnail`), D-VS-3 | not checked live: saving question details, signed-in save, Blind Spot Explorer with an area, phone width on real data |

| 2026-12-09 / slice G | `npm run typecheck`; `npm run build`; `npx playwright test` (apps/web) | 0; 0; 0 | 56 passed incl. `phone-layout.spec.ts` (3) | live stack not rebuilt (network) |

| 2026-12-09 / slice F | `make test` (API + worker, host); `make migrate-roundtrip`; `npm run typecheck`; `npm run build`; `npx playwright test` | 0; 0; 0; 0; 0 | API 455 passed, worker 96 passed; 0029 up/down/up ok; e2e 53 passed incl. `ways-of-knowing.spec.ts` | API image rebuild blocked by network; dev DB not migrated |

| 2026-12-09 / slice E | `npm run typecheck`; `npm run build`; `npx playwright test` (apps/web) | 0; 0; 0 | 51 passed incl. new `blindspot-explorer.spec.ts`; missing-map and temporal specs adapted | none for web; API rebuild still blocked by network |

| 2026-12-09 / slice D | `npm run typecheck`; `npm run build`; `npx playwright test` (apps/web) | 0; 0; 0 | 50 passed incl. 2 new Comparison Studio tests in `observatory.spec.ts` | API image rebuild still fails (pythonhosted unreachable), live passport check pending |

| 2026-12-09 / slice C | `npm run typecheck`; `npm run build`; `npx playwright test` (apps/web) | 0; 0; 0 | 48 passed incl. new `observatory.spec.ts` (4) | API image rebuild failed (uv numpy download timeout), so no live passport check |

| Date / commit | Command | Exit code | Result / evidence | Blocker |
|---|---|---|---|---|
| 2026-12-08 / 88389aa | `uv run pytest worker/tests/ -q` | 120 | No output. `uv --version` exits 0 with no output, and `snap list uv` says no snap installed. A partial `.venv/` (activate only) was created | Q-07 |
| 2026-12-08 / 88389aa | `uv run pytest apps/api/tests/ -q` | 120 | Same as above, not executed | Q-07 |
| 2026-12-08 / 88389aa | `npm run typecheck` (apps/web) | 126 | `tsc: Permission denied`: node_modules bins lack exec bit (Windows copy) | Q-08 |
| 2026-12-08 / 88389aa | `node node_modules/typescript/bin/tsc --noEmit` (apps/web) | 0 | Clean typecheck | — |
| 2026-12-08 / 88389aa | `vite build --outDir <scratchpad>` (apps/web, via node) | 1 | `Cannot find module @rollup/rollup-linux-x64-gnu`: Windows-installed node_modules | Q-08 |
| 2026-12-08 | `psql … select version_num from alembic_version` (infra-db-1, started then stopped) | 0 | `0019` | — |
| 2026-12-08 / 88389aa+wt | env repair: `uv` 0.13.13 user install (`~/.local/bin`, official installer, sha256-verified, `UV_NO_MODIFY_PATH=1`); `uv python install 3.12` → 3.12.13; `uv sync --frozen --all-packages --all-extras` | 0 | `uv.lock` md5 unchanged | — |
| 2026-12-08 | `npm ci` (apps/web, Node v25.6.0 / npm 11.8.0; CI pins Node 20) | 0 | `package-lock.json` unchanged; Linux rollup native present; audit: 1 critical (maplibre-gl), 1 high (vite), 1 moderate (esbuild) | C4, M2 |
| 2026-12-08 | guard: `pytest` with `BSO_TEST_DATABASE_URL` unset / = dev `bso` | 4 / 4 | Refused before collecting tests | — |
| 2026-12-08 | `make test-db-up` (fresh tmpfs DB, `alembic upgrade head`) | 0 | 0001→0019 | — |
| 2026-12-08 | `make test` → `cd apps/api && uv run --frozen pytest tests -q` | 0 | **144 passed**, 1 warning (8.0 s); dev DB container stopped throughout | — |
| 2026-12-08 | `make test` → `cd worker && PYTHONPATH=src uv run --frozen pytest tests -q` | 0 | **23 passed** | — |
| 2026-12-08 | `npm run typecheck` / `npm run build` (apps/web) | 0 / 0 | build ok, chunk-size warning | — |
| 2026-12-08 | `uv run ruff check apps/api/src worker/src packages/domain/src` | 1 | 36 errors (31 fixable), pre-existing | H3 |
| 2026-12-08 | `uv run ruff check apps/api/tests worker/tests` | 1 | 91 errors, the same set as HEAD (0 introduced) | H3 |
| 2026-12-08 | `PYTHONPATH=apps/api/src:worker/src uv run mypy apps/api/src worker/src packages/domain/src` | 1 | 86 errors in 16 files (type-arg 30, union-attr 29, unused-ignore 11), pre-existing | H3 |
| 2026-12-08 | `python3 .claude/hooks/guard_git.py --self-test` + bash simulation of settings.json commands | 0 | push / -C push / remote add / init / bad JSON / no python → exit 2 (blocked); status → 0 | — |
| 2026-12-08 | Judge round (independent subagent, read-only) on guard/hooks/CI/inventory | — | 2 major + 7 minor, all fixed or recorded: guard bypasses (quotes, `$IFS`, aliases, `git-push`, `gh api`) now blocked; trim_docker comment/heredoc wrapping fixed; `?database=` override refused (exit 4); Makefile refuses non-`_test` URL; compose `-p bso-test`; C2/C3 downgraded to high; M5/M6 recorded | — |
| 2026-12-08 | after fixes: guard self-test (27 block / 9 allow cases); `make test-db-down && make test-db-up && make test` | 0 | 144 + 23 passed; ruff on tests still 91 (= HEAD) | — |
| 2026-12-08 | Judge round 2 (Opus, independent, read-only) on the post-fix diff | — | 2 major + 4 minor, all fixed: `%64atabase` / userinfo URL tricks (API now parses with SQLAlchemy `make_url`; worker decodes the query and refuses `@`, `/`); guard word-joining (`pu""sh`, `p\ush`, `$'\x70ush'`), `$var push`, `send-pack`, `gh api` implicit POST / graphql, case-insensitive config keys; `.git/` writes via Edit/Write now guarded; non-string input fails closed; `logs -tf`; Makefile uses the same SQLAlchemy check. False positives cut (per-command segments; `stash push`, `--get` allowed) | — |
| 2026-12-08 | after round-2 fixes: guard self-test (37 block / 16 allow); 4 bypass URLs × api/worker/make; `make test-db-up && make test` | 0 | all bypass URLs refused (exit 4/2); 144 + 23 passed; ruff tests 90 (HEAD 91) | — |
| 2026-12-08 / 6cd5be9 | **live hook check, fresh session in repo root:** `claude -p … --allowedTools "Bash(git push --dry-run no-such-remote-hooktest)"` | 0 | Blocked **before git ran**: `PreToolUse:Bash hook error: […guard_git.py…]: D-06: git push needs explicit owner approval…`. The same session quoted CLAUDE.md D-06 (instructions loaded). Q-03 closed for Linux | — |
| 2026-12-08 | live hook check: `git push --dry-run no-such-remote-hooktest` | 128 | NOT blocked: this session was launched from the parent folder, so project hooks were never loaded. Re-verify after restarting in the repo root | Q-03 |
| 2026-12-08 / M02-S1 | hook check in a fresh repo-root session: dry-run push to `no-such-remote-hooktest` | blocked | `PreToolUse:Bash hook error … D-06` before git ran | — |
| 2026-12-08 / M02-S1 | `scripts/lint_ratchet.py --init` (one-off bootstrap, D-S1-7) | 0 | baseline ruff 133 (src 36 + tests 90 + `scripts/seed_bellandur.py` 7), mypy 86: matches the earlier ledger counts | — |
| 2026-12-08 / c652153 | `scripts/ci_local.sh` (clean clone, Node 24.23.0, uv 0.13.13) | 1 | **Failed honestly:** alembic needs `JWT_SECRET` (only in the gitignored `.env`), and `tee /dev/stderr` truncated the log. Fixed in aa8b085 | — |
| 2026-12-08 / aa8b085 | `scripts/ci_local.sh` | 0 | All steps exit 0: `uv sync`, test-db up, migration round-trip (1 head, up/down/up, PostGIS 3.4.3), **144 API + 23 worker passed**, ratchet ok (133/86), `npm ci` + typecheck + build, assets ok (WARNING known-missing `city-thumbnail.jpg`), tracked tree unchanged | — |
| 2026-12-08 / aa8b085 | negative tests on a temp clone | 1,1,1,1,1,2,2,2 | New ruff error → 1. New mypy error → 1. Substitution (fix F401 in api, add F401 in worker; totals equal) → 1. Missing `/assets/x.png` → 1. pyproject change without lock update: `uv sync --frozen` **0 (does not detect)**, `--locked` 1, so CI switched to `--locked` (9f5ca0b). Ruff crash (bad rule) → 2. Mypy crash (bad python_version) → 2. Node v25 vs `.nvmrc` → `ci_local.sh` 2. Self-test asserts (garbage output, exit-code mismatch, substitution) exit 0 | — |
| 2026-12-08 / 9f5ca0b | workflow YAML parse (PyYAML) | 0 | Triggers: push `**` / pull_request / workflow_dispatch. `permissions: contents: read`. Actions pinned to SHAs whose `action.yml` inputs were read. **actionlint not run:** the session's permission classifier denied `docker run` | — |
| 2026-12-08 / 9f5ca0b | Judge round (Opus, independent, read-only) on the S1 workflow, scripts and Makefile | — | 0 blocker, 1 major, 6 minor. Fixed in 1477823: scripts not executable in git (major); stale baseline hid new errors (ratchet now fails until lowered); PostGIS check proved nothing (now asserts downgrade drops `bso` and head has tables); ratchet skipped after test failure (`!cancelled()`); main runs cancelled each other; asset regex matched `//host/x.png` and stale exemptions went unnoticed. Renamed-file debt needs a hand edit of the baseline (documented, D-S1-7). Not fixed: push + PR double runs (cost only) | — |
| 2026-12-08 / 1477823 | `make ci-local` (clean clone, Node 24.23.0) | 0 | All steps 0: round-trip `db head` 35 tables / `db base` schema dropped / `db head`; 144 API + 23 worker passed; ratchet ok; web build; assets ok. Stale-baseline test on a temp clone: plain run 1, `--lower` 0, then 0 with the baseline restored | — |
| 2026-12-08 / 84e43f6 | re-parse final `ci.yml` (PyYAML) | 0 | `cancel-in-progress` = `${{ github.ref != 'refs/heads/main' }}`; both `if:` = `${{ !cancelled() }}`, intact | — |
| 2026-12-08 / M02-S1A | `curl -I` of the fixture thumbnail hrefs (no credentials) | 0 | Earth Search S3 → 200 `image/jpeg`, no redirect. CDSE `catalogue…/$value` → 301 to `download.dataspace.copernicus.eu`, `application/octet-stream`, so CDSE thumbnails are disabled | — |
| 2026-12-08 / 64cbd36 | `npm run test:unit` (node --test, Node 24.23.0) | 0 | 5 policy tests passed (schemes, credentials, ports, malformed/relative, look-alike hosts, unknown/disabled/prototype provider keys) | — |
| 2026-12-08 / 64cbd36 | `node scripts/check-html-sinks.mjs --self-test` / scan | 0 / 0 | 16 cases; 53 files parsed, 0 sinks. Run against the pre-fix `InvestigationMap.tsx`: exit 1, flags `:143 call .setHTML()` | — |
| 2026-12-08 / 64cbd36 | `npx playwright test` (Playwright 1.65.2, chromium headless) | 0 | 8 passed. `--repeat-each=5`: 40/40. **Vulnerable variant** (setHTML popup restored + raw thumbnail href): exit 1, 7/8 failed (all 4 XSS, both empty-description cases, thumbnails). The unicode/multiline test passes on both, as it should, since it is not an attack | — |
| 2026-12-08 / 64cbd36 | `make ci-local` (clean clone) | 0 | All steps 0, including the new `web-security` and `web-e2e`; 144 API + 23 worker tests; ratchet ok | — |
| 2026-12-08 / 64cbd36 | `npm audit` after adding `@playwright/test` | 1 | Same 3 known advisories (maplibre-gl, vite, esbuild; S2A); no new ones | C4 |
| 2026-12-08 / 64cbd36 | Judge round (Opus, independent, read-only) on S1A | — | 0 blocker, 0 major, 4 minor; URL-policy probes found no bypass. Fixed in e918d98: guard missed object-literal keys / `Reflect.set`; CI skipped e2e after an earlier failure; comparison-studio thumbnails had no browser test; failed approved image left a blank box. Noted, out of scope: `ComparisonMapView.tsx:13` passes `s3_uri` to TiTiler unchecked (existing TiTiler blocker, M02-S4) | — |
| 2026-12-08 / e918d98 | sink guard self-test; `playwright test --repeat-each=3`; studio test against the raw-href variant | 0; 0; 1 | 20 cases; 27/27; the studio test fails at the `src` attribute check on the vulnerable variant | — |
| 2026-12-08 / e918d98 | `make ci-local` (clean clone) | 0 | All steps 0: 144 API + 23 worker, ratchet, web build, assets, `web-security` (20 guard cases, 5 unit tests), `web-e2e` **9 passed** | — |
| 2026-12-08 / 247e98c | WebGL renderer probe in Playwright headless Chromium | 0 | `ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)))`: software rendering, no GPU needed, so GitHub runners (no GPU) should behave the same. Not observed remotely yet. CI Playwright install now `npx --no-install` (fails closed) | — |
| 2026-12-08 / c529e89 | S1A closure: `playwright test` (preview + `vite dev` StrictMode project) | 0 | 15 passed (10 preview, 5 `@lifecycle` under StrictMode). Mutation: no `map.remove()` in cleanup → StrictMode lifecycle test fails; per-update handler registration → duplicate popup, `toHaveCount(1)` fails. Guard self-test 24 cases (optional chaining, template-literal keys, parenthesised writes, lowercase `srcdoc`) | — |
| 2026-12-08 / c529e89 | S1A closure review (Opus, read-only) | — | 0 blocker, 1 major (docs not yet updated), 4 minor (unverified image still in `public/`, hero placeholder contrast ~4.0:1, cold `vite dev` dep-reload risk, import order). All fixed in the next commit | — |
| 2026-12-08 / c95630a | `npm audit` after S2A (maplibre-gl 5.24.1, vite 6.4.6, esbuild 0.25.12) | 0 | **0 vulnerabilities** (was 1 critical, 1 high, 1 moderate). Python: OSV querybatch over 100 `uv.lock` packages → 0 advisories (control query jinja2 2.10 → 12). [Report](M02-S2A_DEPENDENCY_REPORT.md) | C4, M2 closed |
| 2026-12-08 / c95630a | MapLibre 5 smoke e2e + full suite | 0 | 18 passed. Found and fixed a pre-existing React #185 render loop when enabling an NDVI layer | — |
| 2026-12-08 / c95630a | S2A review (Opus, read-only) | — | 0 blocker, 0 major, 4 minor: style switch loses AOI overlay (confirmed by test: 718 → 88 outline pixels), dev TiTiler `:8080` not blocked in e2e, smoke steps that could not fail, reachability wording. All fixed in bf7c41d | — |
| 2026-12-08 / bf7c41d | basemap-switch test against the old overlay code; `--repeat-each 8` | 1; 0 | old code fails (outline lost after switch); 24/24 stable | — |
| 2026-12-08 / bf7c41d | `make ci-local` (clean clone, Node 24.23.0) | 0 | All steps 0: migrate-roundtrip, 144 API + 23 worker, ratchet ruff 133 / mypy 86 (unchanged), web-check, check-assets, web-security (24 guard cases, 54 files, 5 unit), web-e2e **18 passed** | — |
| 2026-12-08 / edbf7cf | M01-S1: `make migrate-roundtrip` (with legacy seed at 0019 → verify at head) ; `make test` | 0 ; 0 | legacy: 6 tables, owners NULL, FKs resolve, no actor invented (mutation: auto-assigned owner → exit 1); 163 API + 23 worker | H1 closed |
| 2026-12-08 / edbf7cf | S1 review (Opus, read-only) | — | 0 blocker, 3 major (BSO_ENV defaulted to development; unguarded destructive downgrade; revoked dev steward grant re-created), 5 minor. All fixed in f067706 except authorship of claims/limitations/disagreements (debt; they inherit investigation scope) | — |
| 2026-12-08 / f067706 | downgrade 0020 without the override on a DB with actors | 1 (expected) | `refusing to downgrade 0020: 583 actors exist` | — |
| 2026-12-08 / 516ff3e | M01-S2 policy matrix (`tests/test_m01_policy.py`) ; `make test` ; ratchet | 0 ; 0 ; 0 | 33 matrix tests; 198 API + 23 worker; ruff 124, mypy 85. Mutation: consent status/expiry removed from the predicate → 3 failed | — |
| 2026-12-08 / ee8da9e | M01-S3: access tests (`tests/test_m01_access.py`) ; `make test` ; ratchet | 0 ; 0 ; 0 | 60-operation inventory (an unclassified route fails); 223 API + 23 worker; ruff 66, mypy 65. Mutation: policy check removed from `get_claim` → 2 failed | — |
| 2026-12-08 / ee8da9e | S3 review (Opus, read-only) | — | 0 blocker, 3 major (shared evidence versions visible/linkable across investigations; provenance trace listed other investigations' experiments; withdrawal reason readable by any member once visible again), 5 minor, test gaps (guest sweep used random ids). All fixed in 000cd5b except the deferred minors in D-M01-6 | — |
| 2026-12-08 / 000cd5b | shared-evidence test through the real endpoint; mutation: old evidence-level predicate | 0; 1 (expected) | Bob cannot read, list, count, reuse or link Alice's version of the same catalogue item; the old predicate fails the test | — |
| 2026-12-08 / 000cd5b | `make migrate-roundtrip` with the 0021 backfill cases seeded at 0019 | 0 | links only the 3 certain versions; 2 uncertain legacy versions are visible to no one | — |
| 2026-12-08 / 000cd5b | `make ci-local` (working tree, Node 24.23.0) | 0 | All steps 0: migrate-roundtrip, 230 API + 29 worker, ratchet ruff 66 / mypy 63, web-check, assets, html-sinks (24 cases, 54 files), e2e 18 passed | — |
| 2026-12-08 / 1359882, 3ed8737 | M02-S2B part 1: production fail-closed config (API + worker), docs off in production, images non-root + `uv sync --locked` ; `docker compose build api worker` ; `id` / `touch /app/x` in both images | 0 ; 0 ; 0 / 1 (expected) | uid 10001, code not writable. 1359882 was committed with a failing ratchet (a pipe hid the exit code); fixed in 3ed8737, not amended | — |
| 2026-12-08 / 8dd8339 | compose `migrate` and `worker` lacked `BSO_ENV` (required since M01-S1 / 1359882): `docker compose up` would have failed at migrate. Added; `docker compose run --no-deps` loads settings in both images | 0 | `migrate development`, `worker development`. Not run: a full `docker compose up` against the dev DB (would migrate owner dev data) | — |
| 2026-12-08 / 86fa2f1 | disposable production-shaped stack (`-p bso-prodcheck`, generated secrets): `config -q` without secrets ; `up --wait db api worker` (twice) ; probes | 1 (expected) ; 1 then 0 ; — | first run: migrate refused dev storage keys (fail-closed; override fixed). Then api healthy, `/openapi.json` `/docs` dev-login 404, read-only root, db unpublished. Project removed | — |
| 2026-12-08 / 86fa2f1 | `find / -name .env` in rebuilt api/worker/migrate images | 0 | 0 files (before: `apps/api/.env` was in the api image; local only, never pushed) | — |
| 2026-12-08 / ff20c16 | test DB recreated from the digest-pinned postgis ; `make test` | 0 ; 0 | 230 API + 29 worker | — |
| 2026-12-08 / 86fa2f1 | S2B review (Opus, read-only) | — | 0 blocker, 2 major (prod command reused the dev project and DB volume; storage credentials uncovered), 7 minor. Fixed or documented in b14a031 ([report](M02-S2B_INFRA_REPORT.md)) | — |
| 2026-12-08 / b14a031 | `make compose-check` ; mutation (name + dev-auth override removed) ; prod stack with storage + tiler profiles ; web image `/assets/nope.js` | 0 ; 2 (expected) ; 0 ; 404 | merged prod config clean; all six services up, only the API published; missing assets 404 with headers | — |
| 2026-12-08 / b14a031 | `make ci-local` (working tree, Node 24.23.0) | 0 | 12 steps 0: roundtrip, 231 API + 30 worker, ratchet ruff 66 / mypy 63, compose-check, web-check, assets, html-sinks, e2e 18 | — |
| 2026-12-08 / 5cca754 | S3 review (Opus, read-only) | — | 0 blocker, 4 major (opposite windings cancel the area cap; no overall provider deadline, 5 retries; no operation allowlist; never-run jobs lock quotas for good), 8 minor. Fixed in fdedb70 except unthrottled write routes (D-S3-1) | — |
| 2026-12-08 / b1b9450 | `test_m02_ssrf.py` ; mutation (pinned pool removed) | 0 ; 1 (expected) | 38 passed; the connect-time test fails without the pinned backend | — |
| 2026-12-08 / fdedb70 | mutation (signed area sum restored) | 1 (expected) | winding test fails | — |
| 2026-12-08 / fdedb70 | `make ci-local` (working tree, Node 24.23.0) | 0 | 0 failed steps: roundtrip, 307 API + 30 worker, ratchet ruff 59 / mypy 59, compose-check, web-check, assets, html-sinks, e2e 18 | — |
| 2026-12-08 / 177d3cc | tiler isolation in disposable `bso-prodcheck` (host :8080 ; tiles net -> tiler ; default net -> tiler ; tiles net -> internet DNS ; -> 1.1.1.1 raw IP ; GDAL remote URL ; tiles net -> storage) | — | refused (curl 7) ; 200 ; name not resolved ; not resolved ; network unreachable ; 500 ; 200. Project removed (`down -v`) | — |
| 2026-12-08 / 177d3cc | e2e raster test ; mutation (old direct TiTiler URL) ; compose-check mutation (tiles network not internal) | 0 ; 1 (expected) ; 2 (expected) | tiles only from same-origin API with the token, never :8080/s3 | — |
| 2026-12-08 / 177d3cc | S4 review (Opus, read-only) | — | 0 blocker, 3 major (tiles never rendered: GDAL virtual-host addressing; tile requests held DB connections; VRT input lets GDAL fetch internal URLs), 6 minor. Fixed in 1168cf1 except: tiler uses read-write S3 key and writable root in prod (D-S4-2) | — |
| 2026-12-08 / 1168cf1 | real tiler smoke in disposable project (COG in MinIO, shipped tiler config) | — | z0 tile 200 image/png (855 B); out of bounds 404 -> API 204. Project removed | — |
| 2026-12-08 / 1168cf1 | `make test` ; `make compose-check` ; `make ratchet` | 0 ; 0 ; 0 | 318 API + 58 worker; ratchet ruff 45 / mypy 55 (lowered after real decreases) | — |
| 2026-12-08 / 1168cf1 | flaky check: terminated-connection, lost-lease, cancel tests x10 | 0 | 10/10 after DB_ERRORS fix (InternalClientError escaped the heartbeat before) | — |
| 2026-12-08 / 1168cf1 | mutation (GTiff driver pin removed) | 1 (expected) | VRT test fails | — |
| 2026-12-08 / 1168cf1 | S5 review (Opus, read-only) | — | 1 blocker (worker image cannot import rasterio), 6 major (budget vs worker memory, late cancel as LOST, child survives stop, unrecorded publish errors, hung renewal, provenance/integrity flag), minors. Fixed in 61adabb (open minors in report §12) | — |
| 2026-12-08 / 61adabb | `make worker-image-check` ; mutation (child-kill finally removed) | 0 ; 1 (expected) | rasterio + GDAL 3.12.2 import as uid 10001, read-only root, /scratch writable ; "DID NOT RAISE ProcessLookupError" | — |
| 2026-12-08 / 61adabb | `npm audit` ; OSV querybatch (100 Python pins, control jinja2 2.10) | 0 ; — | 0 vulnerabilities ; 0 advisories (control 12) | — |
| 2026-12-08 / 61adabb | **`make ci-local` (clean clone, Node 24.23.0)** | **0** | 0 failed steps: roundtrip, 318 API + 61 worker, ratchet ruff 45 / mypy 55, compose-check, worker-image-check, web-check, assets, html-sinks, e2e 18 | — |
| 2026-12-08 / dcc105b | full-stack run of shipped dev compose in disposable `bso-prodcheck` (`up --build` ; storage-init ; real worker on a seeded sentinel2_ndvi job ; owner tile via API ; guest tile ; out-of-bounds tile ; SIGTERM worker ; `down -v`) | 0 | health 200 ; bucket created (exit 0) ; job FAILED METADATA_MISSING, attempt recorded ; 200 image/png 855 B, private, no-store ; 404 ; 204 ; exit 0 ; removed | — |
| 2026-12-08 / working tree before F-11 commit | `make storage-check` (run 5, isolated project, real Earth Search) | 0 | 0 failed in 1497 s: real NDVI SUCCEEDED (1417 s, transfer-bound, D-F-12); manifest sha matches; owner tile 200, guest/other 404; worker If-None-Match probe refused (that run's probe accepted any StorageError; the 412 cause is verified in the probe-only row below); raw overwrite keeps 2 versions | — |
| 2026-12-08 / working tree before F-11 commit | `make backup-drill` run 3 | 1 | source half ok; `pg_restore`: schema "topology" already exists (PostGIS image creates it in every new db). Reproduced and fix verified in a throwaway `bso-db:local` container (D-F-13) | — |
| 2026-12-08 / working tree before F-11 commit (differs only by the isolated override's db port reset) | **`make backup-drill` run 4** | **0** | 0 failed checks: real NDVI SUCCEEDED (1086 s); backup 0.7 s, 0.4 MB; restore to closed gate 17.1 s, to serving 32.2 s, total 1174.7 s; checksums, references, alembic head, disclosure state equal; 503 before reconcile; post-backup withdrawal honoured; owner tile 200 after reconcile | — |
| 2026-12-08 / F-11 commit `692fd43` | `make test` ; `make ratchet` | 0 ; 0 | 381 API + 62 worker passed; ruff 45 / mypy 55 | — |
| 2026-12-08 / M03-S1a commit | `make test` ; `make ratchet` ; `npm run typecheck` ; `npm run build` ; `npx playwright test` | 0 ; 0 ; 0 ; 0 ; 0 | 393 API (12 new broker tests) + 62 worker; ratchet ok; 22 e2e (new: broker on Enter only, attribution, `/map` URL without geometry, no external geocoder host); bundle has no nominatim URL | — |
| 2026-12-08 / M03-S1a commit | real broker call on dev stack (`POST /api/v1/places/search` "Bellandur Lake", then repeat) | — | 1 whitelisted OSM result with attribution; repeat answered from the cache | — |
| 2026-12-08 / M03-S1b commit | `make test` ; `make ratchet` ; `npm run typecheck` ; `npm run build` ; `npx playwright test` | 0 ; 0 ; 0 ; 0 ; 0 | 403 API (10 new AOI/T01 tests) + 62 worker; ratchet ok; 23 e2e (new: superseded discovery aborted, late answer not shown, server area check shown) | — |
| 2026-12-08 / M03-S1b commit | mutation: Explore discovery without the abort signal | 1 (expected) | stale.spec: expected 1 aborted request, received 0 | — |
| 2026-12-08 / M03-S1b commit | live `POST /api/v1/aoi/validate` on dev stack, clockwise city box | — | 750.2 km², returned counter-clockwise; discovery eligible, sentinel2_ndvi not (max 25) | — |
| 2026-12-08 / `6fbfa2d` | storage permission checks only (isolated `bso-storagecheck`, no NDVI chain; tightened probe) | 0 | 0 failed: scoped tiler/worker permissions as before; worker put of an existing key refused with `PreconditionFailed` (412) as the chained cause; raw overwrite keeps 2 versions | — |
| 2026-12-08 / `6fbfa2d` | **`make ci-local` (clean clone, Node 24.23.0)** | **0** | 14 steps exit 0: roundtrip, 403 API + 62 worker, ratchet, compose-check, worker-image-check, image-scan, web-check, assets, web-security, 23 e2e, tracked files unchanged | — |
| 2026-12-08 / M03-S2 commit | `make test` ; `make ratchet` ; `npm run typecheck` ; `npm run build` ; `npx playwright test` | 0 ; 0 ; 0 ; 0 ; 0 | 414 API (11 new handoff tests: dev seam, OIDC bind/cancel/abandon, CAS, expiry, wrong account, sign-out, cross-site) + 62 worker; 23 e2e | — |
| 2026-12-08 / M03-S2 commit | mutation: any sign-in binds the draft | 1 (expected) | `test_another_persons_ordinary_sign_in_discards_the_draft` fails | — |
| 2026-12-08 / M03-S2 commit | real-stack journey (`.claude/skills/run-bso/handoff_journey.mjs`: map click -> studio -> save as guest -> reload -> dev sign-in -> restore) | 0 | `/handoff` URL without query; cookie HttpOnly, Lax; draft read back after reload; restored to studio; no request URL carried geometry or a geocoder | — |
| 2026-12-08 / M03-S3 commit | `npm run typecheck` ; `npm run build` ; `npx playwright test` | 0 ; 0 ; **1 (corrected 2026-12-09)** | **Correction:** 26 passed, 1 failed (output was read with `tail -1`, which hid the failure): the thumbnail security test never mocked `/aoi/validate`, which M03-S3 made a precondition of search. Fixed in M04-S2. Original note: 26 e2e (new: keyboard-only place -> area flow; accessible names on /map, /handoff, studio) | — |
| 2026-12-08 / M03-S3 commit | real-stack refine check (map click -> "Use an analysis-sized area") | 0 | server: 226.3 km² discovery only -> 22.4 km² small enough for NDVI | — |
| 2026-12-09 / M04-S1 commit | `make test` ; `make ratchet` ; `npx playwright test` ; `npm run build` | 0 ; 0 ; **1 (corrected)** ; 0 | 422 API (8 new discovery tests on live-trace items) + 62 worker; ratchet lowered to ruff 42; **27 passed, 1 failed** e2e (same hidden failure, see M03-S3 row) | — |
| 2026-12-09 / M04-S2 commit | `make test` ; `make ratchet` ; `npm run build` ; `npx playwright test` (pass and fail lines read) | 0 ; 0 ; 0 ; 0 | 425 API (3 new T03 tests + stored-key assert) + 62 worker; ratchet ruff 41; **28 passed, 0 failed** e2e | — |
| 2026-12-09 / M04-S2 commit | dev migrate 0026→0027; real discovery Bellandur Jun–Nov 2026 | 0 | 46 products, 46 distinct acquisitions, 0 unknown identity | — |
| 2026-12-09 / M04-S3 commit | `make test` ; `make ratchet` | 0 ; 0 | 426 API (sync pinned client refuses internal address) + 70 worker (8 range-reader tests: equal pixels vs whole file, budget, ETag pin, redirect, sidecar, op identity and error code) | — |
| 2026-12-09 / M04-S3 commit | live raster study `scripts/bench_cog_window.py` (pinned / vsicurl / full) | 0 | pinned B04+B08 3.54 MB 17.2 s 99 MB RSS; vsicurl ≤1.34 MB 4.2 s; equal pixel hashes; SCL full vs pinned equal | — |
| 2026-12-09 / M04-S3 commit | `make storage-check` (shipped compose, real worker, Earth Search) | 0 | 0 failed checks in 123 s; **NDVI SUCCEEDED in 25 s** (was 225–1417 s); object = manifest sha256; tiles owner 200, guest/other 404 | — |
| 2026-12-09 / M04-S3 follow-up commit | `make test` ; `make ratchet` ; `npm run build` ; `npx playwright test` (exit codes captured) | 0 ; 0 ; 0 ; 0 | 426 API + 72 worker (range ignored → refused before body; oversized 206 cut off); 31 e2e passed, 0 failed (3 new discovery-failure states) | — |
| 2026-12-09 | live multi-page search via dev API container (max 130) | 0 | copernicus 130/241, 4 requests; earth_search 130/243, 3 requests; all on the configured endpoint host | — |
| 2026-12-09 / M04-S4a commit | roundtrip ; `make test` ; ratchet ; build ; e2e | 0 ; 0 ; 0 ; 0 ; 0 | 428 API (passport fields on both providers' live items; licence reported / UNKNOWN on timeout) + 72 worker; 31 e2e passed | — |
| 2026-12-09 / M04-S4a commit | real journey: dev sign-in → register Earth Search item → passport API + UI | 0 | licence proprietary + ESA legal-notice URL, baseline 05.13, key derived, red scale 0.0001 / offset −0.1 / nodata 0 / uint16; screenshot `evidence/m04-s4-passport.png` | — |
| 2026-12-09 / M04-S4b commit | `make test` ; ratchet ; build ; e2e | 0 ; 0 ; 0 ; 0 | 429 API (render params per operation, unknown op 502) + 74 worker (preview copies the RGB window unchanged; AOI and 8-bit RGB required; s3 TCI not fetchable); 32 e2e passed (basemap "not evidence") | — |
| 2026-12-09 / M04-S4b commit | `make storage-check` (shipped compose, real worker, Earth Search) | 0 | 0 failed in 146 s: NDVI SUCCEEDED 25 s; tiler no egress ×3; cgroup limit 2 GiB; 200-tile burst 200/204/503 only, peak 248 MB, answers after; source preview SUCCEEDED 20 s, manifest names TCI + ETag, owner PNG 200, guest 404 | — |
| 2026-12-09 / M04-S4b commit | real UI journey (dev stack): register scene → Source preview → job SUCCEEDED 12 s → Map layer | 0 | real Sentinel-2 true colour of Bellandur on the map, labelled "provider true colour, not analysis"; `evidence/m04-s4-source-preview-map.png` | — |
| 2026-12-09 / M06-S1 commit | `make test` ; ratchet ; typecheck ; build ; unit ; e2e | 0 ; 0 ; 0 ; 0 ; 0 ; 0 | 439 API + 96 worker (5 missingness golden); 8 unit; 38 e2e (Missing Map table). First e2e run: 4 `@lifecycle` dev-server tests timed out cold under parallel load; alone 5/5 passed, full rerun 38 passed | — |
| 2026-12-09 / M06-S1 commit | `make storage-check` | 0 | 0 failed in 363 s: missingness on the real scene closes (1.6e-7), no evidence created, categorical tile 200, replay reproduced | — |
| 2026-12-09 / M06-S1 commit | real UI (dev stack): Blind Spots → Assess a scene → map + table | 0 | 30 s; 601.00 ha usable on 29 Oct 2026; `evidence/m06-missing-map.png` | — |
| 2026-12-09 / M06-S2 | `make test` ; ratchet ; typecheck ; build ; e2e | 0 ; 0 ; 0 ; 0 ; 0 | 446 API (7 new in `test_m06_temporal.py`) + 96 worker; ratchet ruff 41 / mypy 55 unchanged; 40 e2e (2 new `temporal.spec.ts`) | — |
| 2026-12-09 / M06-S2 | live endpoint (dev stack, Earth Search) + real UI (Blind Spots → Assess availability) | 0 | 12 acquisitions / 46 d and 89 / 1 y, both complete, no false gaps after the tolerance fix; UI rendered, no page errors | — |
| 2026-12-09 / D-M03-5 | typecheck ; build ; e2e ; real UI drag on /map | 0 ; 0 ; 0 ; 0 | 40 e2e (maplibre spec: drag outside pans, drag inside moves the box, scale unchanged); real UI: box moved 22.02° N, 78.50° E → 22.00° N, 78.55° E, then Explore this area → /explore/compare, no page errors | — |
| 2026-12-09 / slice B (D-M03-6) | typecheck ; build ; unit ; e2e ; real UI /map desktop + 390×844 | 0 ; 0 ; 0 ; 0 ; 0 | 11 unit, 44 e2e (4 new area.spec.ts); live: 2 km radius at Bellandur → 15.9 km², '50+ products (more not fetched)', footprints layer on, no page errors | — |
| 2026-12-09 / slice C partial (wip) | `make test` ; typecheck ; build ; e2e | 0 ; 0 ; 0 ; 0 | 447 API (candidate passport test) + 96 worker; 44 e2e. Page body rewrite pending (see SESSION_HANDOFF) | — |
| 2026-12-09 / M05-S5 review fixes | `make test` ; ratchet ; typecheck ; unit ; e2e ; `make storage-check` | 0 ; 0 ; 0 ; 0 ; 0 ; 0 | 439 API + 91 worker; 8 unit; 37 e2e (masked pixel "not 0"); storage-check 0 failed in 212 s incl. real point inspection (valid 0.8805 = raster; masked null; other account 404) | — |
| 2026-12-09 / M05-S5 review fixes | real UI (dev stack): layer About (method, provenance, limitations); Compare tab Split shows real layers | 0 | `evidence/m05-layer-about.png`, `evidence/m05-compare-tab-split.png` | — |
| 2026-12-09 / M05-S5 commit | `make test` ; ratchet ; typecheck ; build ; unit ; e2e | 0 ; 0 ; 0 ; 0 ; 0 ; 0 | 439 API + 91 worker; 8 unit (tile retry); 36 e2e (compare form allowed / refused) | — |
| 2026-12-09 / M05-S5 commit | real UI journey (dev stack): 2 scenes → NDVI ×2 → verdict → difference → replay → side by side → pixel values | 0 | replay reproduced, max diff 0 over 59 591 px; 30 tiles, 0 non-200; `evidence/m05-compare-journey.png` | — |
| 2026-12-09 / M05 ordering fix | `make test` ; ratchet ; `make storage-check` | 0 ; 0 ; 0 | 438 API + 91 worker; storage-check 0 failed in 226 s: client sent newest first, server ordered 2026-10-29 → 2026-11-23 | — |
| 2026-12-09 / M05-S4 commit | `make test` ; ratchet ; build ; e2e | 0 ; 0 ; 0 ; 0 | 437 API + 90 worker; 34 e2e (processing.spec: one scene, 2.0.0, AOI; products not offered as scenes) | — |
| 2026-12-09 / M05-S4 commit | `make storage-check` | 0 | 0 failed in 165 s, incl. difference tile owner PNG 200 (rdbu), guest 404 | — |
| 2026-12-09 / M05-S4 commit | real UI journey (dev stack): Map tab → Compute NDVI → SUCCEEDED 21 s → details → layer | 0 | profile shown not validated; 99.2 % usable; mean 0.564; `evidence/m05-ndvi-journey.png` | — |
| 2026-12-09 / M05-S3 commit | `make test` ; ratchet | 0 ; 0 | 437 API (changed input → new fingerprint; ordered inputs keep order; replay route in the access matrix) + 90 worker (pinned ETag gone → ORIGINAL_INPUT_UNAVAILABLE; replay of a difference reproduces exactly and detects a tampered original) | — |
| 2026-12-09 / M05-S3 commit | `make storage-check` | 0 | 0 failed in 185 s: replay NDVI 2.0.0 (3 ETag-pinned live reads) reproduced, max abs diff 0.0 over 60 082 px, stats equal; replay of the difference (2 sha256-pinned products) reproduced over 59 591 px; planted orphan attempt object listed, removed by `--delete`, published object intact | — |
| 2026-12-10 / D-SRC-5 | `make test` ; typecheck ; build ; e2e ; live NDVI job + replay + tile | 0 ; 0 ; 0 ; 0 ; 0 | API 514 + worker 98; 92 e2e | PC terms unverified |
| 2026-12-10 / D-SRC-4 | `make test` ; typecheck ; build ; e2e ; live radar search + picture | 0 ; 0 ; 0 ; 0 ; 0 | API 513 + worker 96; 91 e2e | Planetary Computer terms unverified |
| 2026-12-10 / D-SRC-3 | `make test` ; typecheck ; build ; e2e ; live comparison | 0 ; 0 ; 0 ; 0 ; 0 | API 511 + worker 96; 90 e2e (places landmark test flaky under full-suite load, 23/23 alone) | Planetary Computer terms unverified |
| 2026-12-10 / D-UX-3 | typecheck ; build ; e2e ; live UI select + menus | 0 ; 0 ; 0 ; 0 | 90 e2e; web only, API and worker unchanged | — |
| 2026-12-10 / D-SRC-2 | `make test` ; typecheck ; build ; e2e ; live terrain read | 0 ; 0 ; 0 ; 0 ; 0 | API 506 + worker 96; 89 e2e; live GLO-30 read for a Bengaluru area 860-916 m; API image needs libexpat1 | — |
| 2026-12-10 / D-SRC-1 | `make test` ; typecheck ; build ; unit ; e2e ; live Earth Search check | 0 ; 0 ; 0 ; 0 ; 0 ; 0 | API 503 + worker 96 (unchanged); 18 unit; 88 e2e. Live: Landsat search 9 scenes, passport, registration, sensor passport, temporal gaps, NDVI refusal; real UI lists 17 scenes for a Oct–Dec window | — |
| 2026-12-10 / D-SEC-2 | `make test` ; compose-prod check ; capability start checks (db, minio) | 0 ; 0 ; 0 | API 501 + worker 96 (adds stewards-only visibility, post-review consent, input bounds, STAC redirect-host tests); `make ratchet` fails on the pre-existing baseline only | — |
| 2026-12-09 / D-SEC-1 | `make test` ; typecheck ; build ; e2e ; compose-prod check | 0 ; 0 ; 0 ; 0 ; 0 | API 497 + worker 96; 87 e2e; `check_compose_prod.py` ok. Security fixes per D-SEC-1; partial audit, open items listed there | — |
| 2026-12-09 / D-UX-1, D-UX-2 (uncommitted) | `make test` ; typecheck ; build ; unit ; e2e | 0 ; 0 ; 0 ; 0 ; 0 | API 496 + worker 96 (places fallback, matched_query); 18 unit (areaGeometry: bounds, validity, move, resize, restore); 87 e2e passed (adds polygon draw → discovery body carries the 5-corner ring and the same ring reaches /explore/place; crossing polygon refused; side-handle resize; corner drag + put-back; 8-acquisition compare; NDVI/Radar dialog; 5-day default). Real stack on 4173 with `PUBLIC_BASE_URL=http://localhost:4173` | — |
| 2026-12-09 / M05-S2 commit | `make test` ; ratchet | 0 ; 0 | 435 API (compatibility rule: radar vs optical, cross-zone, grid, AOI, method, kind; raw scenes refused at creation and by the endpoint; access matrix) + 88 worker (difference over common valid pixels inside the AOI, missing by side) | — |
| 2026-12-09 / M05-S2 commit | `make storage-check` (real worker, two Earth Search dates on 43PGQ) | 0 | 0 failed in 166 s: NDVI 2.0.0 both dates; server allows the two products, refuses raw scene vs product; difference SUCCEEDED 5 s, staged by checksum; 2026-10-29 → 2026-11-23 common 5.959 km², missing only in the later scene 4.91 ha, mean difference −0.0132; stored object matches its manifest | — |
| 2026-12-09 / M05-S1 commit | `make test` ; ratchet ; build ; e2e | 0 ; 0 ; 0 ; 0 | 430 API + 87 worker (golden arrays: raw = pre-adjusted = 0.6, double offset would give 1.0; missing/conflicting metadata blocks ×7; per-reason masks; area stats over polygon; dropped connection retried once, then INPUT_DOWNLOAD_RETRYABLE); 33 e2e | — |
| 2026-12-09 / M05-S1 commit | `make storage-check` (real worker, Earth Search, NDVI 2.0.0) | 0 | 0 failed in 129 s: SUCCEEDED 30 s; calibration (−0.1, raw) per band, nir/red/scl ETags; AOI 6.010 km², valid 5.959 km², coverage 0.992, area-weighted mean 0.564; excluded nodata 300 m², zero denominator 400 m², negative reflectance 49 100 m² | — |
| 2026-12-09 / `8dc0225` | clean-clone `make ci-local` (Node 24.23.0) | 0 | 0 failed steps: 430 API + 74 worker + 33 e2e; migrations 0026–0028 apply from scratch | — |
| 2026-12-09 / M04 review commit | `make test` ; ratchet ; e2e ; `make storage-check` | 0 ; 0 ; 0 ; 0 | 430 API (passport contract) + 74 worker; 33 e2e passed (passport rendered from the contract fixture; fails against the pre-fix component); storage-check 0 failed, NDVI and preview objects match their manifest sha256 | — |
| 2026-12-09 | live cross-account version visibility (dev API) | — | account B sees only its own version (v6 of 6); guest 404 | — |
| 2026-12-09 | live STAC trace: Earth Search + configured Copernicus endpoint, T43PGQ, 2026-11-15..30 | — | 4 items each, same platform / grid:code / datatake id; item ids and datetimes differ (18 min); fixtures `live_20261209_*` | — |
| 2026-12-09 / M04-S1 commit | real discovery via dev API, ≤30% cloud, Jun–Nov 2026 | — | before: 6 returned, truncated, total unknown, filter local; after (query extension): 6 of 6, complete, provider-filtered | — |
| 2026-12-08 | remote GitHub Actions run; actionlint | pending | Owner-recorded as **pending** (approval 2026-12-08): S1 + S1A CI not yet observed on GitHub; actionlint not run (D-S1-11). Do not claim remote CI green | — |
| 2026-12-08 | CI inspected (`ci.yml`, never run on GitHub: `gh run list` empty) | — | API job: ruff, mypy, `alembic upgrade head`, pytest against service DB `bso`. Web job: `npm ci`, typecheck, build. **No worker test job** (ROADMAP M02 gap) | — |

## Capability inventory

During M00, record existing implementation path, actual API/schema, tests, component IDs, target module and status (verified / unverified / partial / inconsistent / missing / blocked). Preserve existing work and reconcile conflicts.

## Scientific, security and governance release gates

- Scientific method profiles, calibration, mask rules and reproducibility: validation pending.
- Identity, scoped access, consent and withdrawal enforcement: current implementation must be audited.
- Pilot site/question, ethics, recruitment, reviewer authority, privacy, hosting and sustainability: confirm collaboratively; no approvals implied.
- Participant-facing release: not assessed; default to blocked until applicable release gates pass.

## Decision log and next steps

1. Verify local repository, branch, commit, uncommitted changes and current migrations.
2. Read existing CLAUDE.md and installed /100x instructions.
3. Reconcile the existing code and docs with the approved target design; record actual test results.
4. Plan dependency-ready M01 and M02 slices after M00 audit. Do not change code before the required approval.

After each module, record changes, actual test evidence, unresolved risks, separate engineering/science/security/participant/governance completion, and next dependency-ready slice. Use the module Definition of Done, not this starter alone, as the completion contract.

## Local commits (not pushed)
| Commit | Hash | Contents |
|---|---|---|
| A | `9f80269` | test isolation, Makefile, CI DB env, portable hooks (21 files) |
| B | `6cd5be9` | docs + project memory (73 files): CLAUDE.md, docs/architecture, docs/implementation, docs/product |
| S1-1 | `c652153` | M02-S1 CI: workflow, `.python-version`, `.nvmrc`, Makefile CI targets, ratchet + baseline, asset/DB checks, `ci_local.sh`, fonts + OFL, pending docs |
| S1-2 | `aa8b085` | alembic placeholder `JWT_SECRET`; heads check no longer truncates logs |
| S1-3 | `9f5ca0b` | `uv sync --locked` |
| S1-4 | `1477823` | judge-round fixes |
| S1-5 | `84e43f6` | ADR status mapping, credential write-up, S1A plan, memory updates |
| S1A-1 | `64cbd36` | C5 fix, thumbnail policy, Playwright + node --test, AST sink guard, CI wiring |
| S1A-2 | `e918d98` | judge-round fixes |
| S1A-3 | `7a0bb5d` | H7 honest placeholder, S1A closure tests |
| S1A-4 | `c529e89` | Welcome hero placeholder styling |
| S1A-5 | `37b7db6` | S1A closure review fixes, memory |
| S2A-1 | `c95630a` | MapLibre 5.24.1, vite 6.4.6, Node 24 build image, smoke e2e, React #185 fix, dependency report |
| S2A-2 | `bf7c41d` | review fixes: AOI overlay survives basemap switch, stricter smoke tests, `:8080` blocked in e2e |
| M01-0 | `bf654e1` | M01 plan (S1–S3) |
| M01-S1 | `edbf7cf`, `f067706` | identity and ownership; review fixes |
| M01-S2 | `516ff3e`, `a9aadeb` | central policy + matrix tests; review fixes |
| M01-S3 | `9fa1304`, `ee8da9e`, `000cd5b` | policy enforced on every route; access inventory; version-scoped evidence (0021); review fixes |
| M02-S2B | `1359882`, `3ed8737`, `8dd8339`, `86fa2f1`, `ff20c16`, `b14a031` | fail-closed prod config and compose override, digest-pinned non-root images, no secrets in images, compose-check ([report](M02-S2B_INFRA_REPORT.md)) |
| M02-S3 | `ee1fcde`, `563f4ce`, `05e70eb`, `5cca754`, `fdedb70` | admission: body cap, AOI/date validation, rate limits, upstream slots, provider deadline, pixel budget, job quotas, per-experiment idempotency (0022), operation allowlist, paged lists; review fixes |
| M02-S4 (part) | `b1b9450` | SSRF guard: global-only IPs incl. embedded IPv4, pinned connections, checked redirects, download cap |
| M02-S4 | `177d3cc`, `1168cf1` (review fixes) | internal-only TiTiler on `tiles` network (no egress, no port), authorized tile endpoint by experiment id, products-bucket-only objects, fixed rendering, no-store, web via API with token |
| M02-S5 | `1168cf1`, `61adabb` (review fixes) | worker engine: claim/lease/heartbeat/fence, bounded retries, cancel, recovery, child-process limits, attempt-scoped artifacts, fenced publication with provenance; cancel endpoint |
| M01-S4 | `7b01ed2`, `31cce48`, `578acf0` | OIDC BFF (Auth0 initial provider), server-side sessions, CSRF, web session client; review fixes (`31cce48`/`578acf0` do not build alone: D-F-1a) |
| F-2 | `c0c2abc` | fail-closed recovery gate (0024), disclosure export/reconcile, worker gate |
| F-5..7 | `1a0e602` | ADR statuses (owner mapping), EO providers, evidence classification |
| F-3/4 | `d764f44` | scoped MinIO identities, read-only TiTiler, storage check, pinned Trivy scan, PostGIS 3.5 + patched images |
| F-10 | `5cc40ad` | commit the request transaction before the response |
| F-11 | (this commit) | review fixes (D-F-11), backup/restore script + drill, worker If-None-Match + bucket versioning, isolated override publishes only the API |

## Completion dimensions (MP§12)
| Module | Engineering | Scientific validation | Security verification | Participant validation | Governance approval | Participant-facing release |
|---|---|---|---|---|---|---|
| M00 | baseline accepted; screen mapping partial, T25 partial, T36 not run | n/a for baseline | test-DB isolation + git guard judged (2 rounds); hooks live check pending | blocked (Q-06) | blocked (Q-06) | **blocked** |
| M01–M17 | see inventory | pending | pending | pending | pending | **blocked** (owner release restriction: C1, C3, C4; C5 fixed locally in M02-S1A, remote CI pending) |

## Slice plan (D-M00-13)
1. M00 transition (done 2026-12-08) → 2. **M02-S1 CI** ([plan](M02-S1_PLAN.md), **implemented locally 2026-12-08; GitHub run pending owner push**) → 2a. **M02-S1A** critical app security ([plan](M02-S1A_PLAN.md), [notes](M02-S1A_SECURITY_NOTES.md); **implemented locally 2026-12-08**: `64cbd36`, `e918d98`) → 2b. ~~M03-S0 honest area preview (H7)~~ **done inside M02-S1A** (owner batch 2026-12-08, `7a0bb5d`) → 3. **M02-S2A** critical/high deps (**done locally 2026-12-08**: `c95630a`, `bf7c41d`; [report](M02-S2A_DEPENDENCY_REPORT.md)) → 4. **M01-S1** identity, ownership, legacy migration (**done locally**: `edbf7cf`, `f067706`) → 5. **M01-S2** central policy (**done locally**: `516ff3e`, review fixes `a9aadeb`) → 6. **M01-S3** enforce on reads/writes (**done locally**: `9fa1304`, `ee8da9e`, `000cd5b`) → 7. **M02-S2B** remaining deps/credentials/infra (**done locally**: `1359882`…`b14a031`, [report](M02-S2B_INFRA_REPORT.md)) → 8. M02-S3 guest abuse + admission → 9. M02-S4 internal TiTiler (+ M04 resolver, R4a) → 10. M02-S5 worker reliability/fencing.

## Q-10 asset audit (apps/web/public/, 2026-12-08)
| Asset | Size | Referenced by (tracked) | Class | Licence / provenance | Sensitive | Proposal |
|---|---|---|---|---|---|---|
| `assets/fonts/playfair-display-{latin,latin-ext,italic-latin,italic-latin-ext}.woff2` | 21–39 KB each | `src/index.css:7-31` | runtime dependency (design system) | SIL OFL 1.1, © 2017 The Playfair Display Project Authors (font `name` table); `OFL.txt` fetched from google/fonts | no | **commit** with `OFL.txt` (in M02-S1) |
| `assets/fonts/OFL.txt` | 4 KB | — | licence | required by OFL to accompany the fonts | no | **commit** |
| `city-thumbnail.jpg` | 782 KB, 1358×784, no metadata | `WelcomePage.tsx:82`, `MapExplorePage.tsx:488,576` | product design asset, used as a fake per-place preview (H7) | **unknown** (Q-14) | unknown | **do not commit** until provenance is known; replace the map usages honestly (M03) | **Resolved 2026-12-08 (M02-S1A, `7a0bb5d`):** all three usages replaced by `ImageUnavailable`; a visible "diarioadn.co" credit on the Welcome hero suggests a third-party news-site source, so the file stays uncommitted and was moved to gitignored `apps/web/.unverified-assets/` (not copied into builds).
Reverse check (every root-absolute asset path in tracked `src/` + `index.html`): the 4 fonts + `city-thumbnail.jpg` only; `index.html` links no favicon (browser `/favicon.ico` 404, cosmetic; deferred F19). No build dependency (Vite builds without `public/`), no test fixtures, no generated output. Clean-clone gap: `npm run build` succeeds, but the app 404s at runtime. M02-S1 adds a CI check that every absolute asset path referenced in `src/` exists in `public/`.

## Environment (verified 2026-12-08)
- Run tests: `make test-db-up && make test` (disposable `bso-test` compose project, port 55432, tmpfs). `make test-db-down` removes it. The dev DB is never used: the conftest guard requires a `*_test` DB.
- Python imports rely on `PYTHONPATH` (no build-system, M3). Alembic: `cd apps/api && DATABASE_URL=… PYTHONPATH=src uv run --frozen alembic …`.

## M00 progress log (2026-12-08)
- Persistent memory set up: CLAUDE.md session-start/end-of-slice rules, MASTER_IMPLEMENTATION_GUIDE, SESSION_HANDOFF, DECISION_LOG, and architecture_index mapped to source files.
- Steps 1 (verify repo/branch/commit/migrations) and 2 (read CLAUDE.md and /100x) are done. Step 3 is partly done: API/worker tests are blocked by the environment.
- API tests (`conftest.py`) have no DB isolation. They use `settings.database_url` (default: the dev DB `bso` on localhost:5432) and write rows into it. Do not run them against a DB holding data you want to keep. Docker images are built `--no-dev`, so they contain no pytest and cannot provide a baseline.
- Session 2: environment repaired, isolated test DB + guard, hooks ported, CI DB env updated, Makefile test targets, full verification, capability inventory written.
- Not done: docs commit (awaiting approval), master prompt merge (Q-01), live hook verification after restart, pilot question/ethics (Q-06; research/release blocker only).

## M01/M02 foundation batch closed (2026-12-08)
Report: [M01_M02_FOUNDATION_REPORT.md](M01_M02_FOUNDATION_REPORT.md). **M01 and M02 are not complete**: OIDC, exports/aggregates and consent semantics (M01); remote CI, backup/restore with the withdrawal-ledger check, and the benchmark (M02) remain. See report §3–§4.

## Standing approval: M03–M07 batch (2026-12-08, D-B-0)
**Active.** [`M03_M07_BATCH_APPROVAL.md`](M03_M07_BATCH_APPROVAL.md): continuous execution through M07 without per-slice approval. The foundation closure finishes first. Not M08+, not M15; no push or deployment.

| 2026-12-09 / D-B-2 Phase A part 1 `1e1dba6` | `uv run --frozen pytest tests/test_m07_capabilities.py tests/test_m01_access.py` (test DB recreated); `npm run typecheck`; `npx playwright test --workers=2` (fixture, mocked API); `node .claude/skills/run-bso/journey.mjs` (real stack: API rebuilt, dev identity) | 0; 0; 0; 0 | API 23 passed; e2e 60 passed (default parallelism flaked, passes at 2 workers); journey wrote 16 screenshots, real question save succeeded | **Supersedes** earlier "built" status of Screens 04/05/11 (D-B-1). Not done: 03a analytics, 03 registry sources, 01 How BSO works, hero imagery, independent review, `make ci-local` |
| 2026-12-09 / M08-S1, M08-S2, M09-S1, imagery (e358591..HEAD) | `make test-db-down test-db-up`; `make test`; `npm run typecheck`; `npx playwright test --workers=2` (65 tests before M09 UI; `drafts` + `review-governance` specs 4); `make check-assets` | 0; 0; 0; 0; 0 | API 483 passed, worker 96 passed; e2e 65 + 4 passed; 19 asset refs, 7 editorial images; migrations 0030-0033 applied on the test DB | Not yet run against the live API image (rebuild in progress); real-stack journey for Screens 01/03/03a, drafts and Screen 14 pending. Drafts and Screen 14 e2e are fixture-only. Consent vocabularies PROVISIONAL; appeals not built. |
| 2026-12-09 / M09-S1, M10, M11, M12 (86cfb0b..HEAD) | `make test-db-up`; `make test`; `npm run typecheck`; `npm run build`; `npx playwright test --workers=2`; `make check-assets`; `make lint` | 0; 0; 0; 0; 0; 0; 2 (two findings predate this batch) | API 493 passed, worker 96 passed; e2e 78 passed; migrations 0033-0035 on the test DB | Live API image not yet rebuilt with M09-M12; real-stack journey and Screens 06-14 fidelity screenshots pending. See M08_M12_PARTICIPATION_REPORT.md. |
| 2026-12-09 / build speed + live check (7bd4294..HEAD) | `docker compose build api` after touching one source file; `node .claude/skills/run-bso/journey-participation.mjs`; `npx playwright test --workers=2`; `make test` | 0; 0; 0; 0 | code-only api rebuild 2.6 s (was ~40 min); migrate exit 0, dev DB at 0035; journey OK desktop+phone; e2e 78 passed; API 493, worker 96 | Defect found live and fixed: draft showed 'unsaved' because jsonb reorders keys. Not exercised live: reviewer view, relationship statement, three pathway save paths, withdrawal UI. |
| 2026-12-09 / reviewer-side live journey | `node .claude/skills/run-bso/journey-review.mjs`; `npx playwright test constellation review-governance` | 0; 0 | review journey OK (assignment, queue, reply, outcome, relationship, withdrawal); 4 e2e passed | Fixed: latest reviewer outcome now shown to the contributor; edge label offset. Not live: three pathway save paths. |
| 2026-12-10 / D-UX-5 scene coverage + one-press NDVI | `make test`; `npm run typecheck`; `npm run build`; `npx playwright test --workers=2`; live `/api/v1/coverage` and a browser walk of `/explore/blind-spots` | 0 | see SESSION_HANDOFF | coverage live with 5 real scenes; one-press NDVI covered by mocked e2e only |
| 2026-12-10 / D-UX-5 fix a90827e (saved MultiPolygon area) | `npm run typecheck`; `npm run build`; `npx playwright test --workers=2`; live save + one-press NDVI | 0; 0; 0 | e2e 95 passed; live NDVI 2 jobs succeeded | |
| 2026-12-10 / D-UX-5 newest scenes when nothing is ticked | `npm run typecheck`; `npm run build`; `npx playwright test --workers=2`; live saved investigation | 0; 0; 0 | e2e 96 passed; live coverage computed with nothing ticked | |
| 2026-12-10 / D-AN-1 observation analysis slice A | `make test`; `npm run typecheck`; `npm run build`; `npx playwright test --workers=3`; live walk of 03, 03a, 05 at Panamaram | 0; 0; 0; 0 | API 523, worker 98, e2e 97 | |
| 2026-12-10 / D-AN-1 review fixes | `make test`; typecheck; build; `npx playwright test --workers=3` | 0; 0; 0; 0 on rerun | API 527, worker 98, e2e 97 | `places.spec.ts` unknown-landmark test is flaky (2 of 15 repeats) |
| 2026-12-10 / D-NAV-1 rail, atlas shell, stewardship | typecheck; build; `npx playwright test --workers=3`; live click-through | 0; 0; 0 | e2e 101 | atlas holds no data |
| 2026-12-10 / D-SEC-3 fixes | `make test`; live coverage, picture and terrain calls | 0; 200s | API 533, worker 98 | web unchanged, e2e not rerun |

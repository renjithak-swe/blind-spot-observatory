# M00 completion report — 2026-12-08

Sources: PROJECT_STATE (test ledger), M00_CAPABILITY_INVENTORY (matrix and defects), DECISION_LOG. This report summarises them. On conflict, those files win.

## 1. Environment status
- **Python:** uv 0.13.13 installed user-level (`~/.local/bin`, official installer, sha256-verified, no shell rc edits). It shadows the broken `/snap/bin/uv`. Python 3.12.13 is managed by uv. `uv sync --frozen --all-packages --all-extras`. `uv.lock` unchanged (md5).
- **Web:** `npm ci` with Node v25.6.0 / npm 11.8.0 (CI pins Node 20). `package-lock.json` unchanged.
- **Install scripts:** esbuild (binary), electron-to-chromium, fsevents (macOS-only, skipped).
- **Test DB:** a disposable `bso-test` compose project (`-p bso-test`, port 55432, tmpfs, user `bso_test`).
  - The conftest guard exits 4 unless the DB name ends in `_test` and no `?database=`/`?dbname=` override is present.
  - The Makefile refuses a non-`_test` URL.
  - The dev DB was not started, migrated or modified during testing.
- **Hooks:** ported to POSIX shell. `guard_git` hardened and fails closed. Simulated on Linux.
  - **Not yet verified live:** this session was started in the parent folder, so the project hooks never loaded.
  - **Windows untested.**
  - Originals are kept in `.claude/hooks/pre-m00/`.

## 2. Repository and migration baseline
- **Branch/HEAD:** `100x/bso-product-design` @ `88389aaa215b` (= the pinned architecture commit), up to date with origin.
- **Working tree:** no app source changed. Modified: CLAUDE.md, Makefile, ci.yml, test files. New untracked files are listed in §9.
- **Migrations:** head `0019`. On the empty test DB, 19 migrations ran up (exit 0), down to base (exit 0) and up again (exit 0), producing 35 tables with PostGIS 3.4.3. The dev DB holds `0019` (read-only check).

## 3. Test results (exact commands in the PROJECT_STATE ledger)
| Check | Exit | Result |
|---|---|---|
| API pytest (isolated DB) | 0 | 144 passed |
| Worker pytest (isolated DB) | 0 | 23 passed |
| Web typecheck / build | 0 / 0 | ok (chunk-size warning) |
| ruff on src / tests | 1 / 1 | 36 / 91 pre-existing (tests: same set as HEAD) |
| mypy | 1 | 86 errors in 16 files, pre-existing |
| npm audit | — | 1 critical (maplibre-gl), 1 high (vite), 1 moderate (esbuild) |
| CI on GitHub | — | never ran; would fail at install (dev extras missing) |

**Environment failures** (all fixed): broken uv (exit 120), Windows node_modules (exit 126 / 1).
**Pre-existing defects:** lint, types, audit and CI; none hide a functional test failure.

## 4. Capability matrix (M00–M17)
Detail: [M00_CAPABILITY_INVENTORY.md](M00_CAPABILITY_INVENTORY.md). Summary:
- **Unsafe:** M01, M09.
- **Partial:** M00, M02, M03, M04, M05, M07, M08, M11, M12.
- **Missing:** M06, M10, M13, M14, M15 (optional), M16, M17.

No module meets its DoD. The passing tests cover E-epic behaviour, not the M-module DoD.

## 5. Critical and high defects
- **Critical:**
  - C1: all GETs are open, with no ownership or visibility filter; withdrawn contributions are readable by id.
  - C4: maplibre-gl XSS advisory.
- **High:**
  - C2: steward-supplied review role.
  - C3: direct browser→TiTiler with `:latest`; generic `/cog`.
  - H1: default credentials in `config.py`.
  - H2: no ownership on writes.
  - H3: CI broken and never run; ruff/mypy debt; no worker job.
  - H4: tracked web code needs untracked `apps/web/public/`.
  - H5: NDVI calibration by flag, no SCL mask.
  - H6: unauthenticated `POST /search`.
- **Medium:** M1–M6. M5 says the guard can be skipped with `--noconftest` and app settings default to the dev DB; M6 says hooks are a Bash-only denylist.

## 6. Collaborative decisions remaining
- **Research/release blocker:** Q-06 (pilot question, participants, ethics). It blocks participant-facing release only. Engineering continues with synthetic fixtures and authorised public data.
- **Engineering:**
  - Q-03: live hook check after restart.
  - Q-05: commit lists.
  - Q-09: OIDC provider, blocks M01-S4 only.
  - Q-10: commit `apps/web/public/`.
  - Q-11: maplibre major upgrade.
- **Process:**
  - Q-01: master prompt to merge; stays open until reconciled.
  - Q-02: epic → module naming.
  - Q-04: `artifact-design` skill missing.
  - Q-12: duplicate fellowship-research folders.

## 7. M00 Definition of Done assessment
| DoD item | Status | Evidence / gap |
|---|---|---|
| Pin HEAD; map routes, migrations, tests | done | §2, inventory, architecture_index |
| Map original screen requirements | **partial** | per-row COMPONENT/ORIGINAL_FEATURE traceability mapping deferred to each module's start |
| Recover or document missing architecture files | partial | the files exist but are untracked until commit 2 is approved |
| Run API/worker/web checks; record commands, exit codes, migration baseline | done | PROJECT_STATE ledger |
| Recruitment, consent/ethics, pilot scope with participants | **blocked** | Q-06, recorded as an explicit blocker (allowed by DoD "Evidence to retain") |
| T25 (migration with legacy ownerless data, deny by default, rollback/restore) | **partial** | only empty DB up/down/up; no legacy data or restore test → M01-S1 / M02 |
| T27 (participant teach-back) | **blocked** | Q-06 |
| T36 (prototype link/fixture verification) | **not run** | design-handoff check, not exercised in M00 |
| Release condition: no real participant data before an ethics process | holds | no participant data exists |

**Verdict:** M00 is complete as an engineering baseline. It is not complete against the full DoD: screen mapping, T25 and T36 are partial or not run, and the research part is blocked.

## 8. Recommended M01 / M02 slices (each one: plan → owner approval → implement → verify → record)
1. **M02-S1: CI green and reproducible** (first; makes every later slice checkable).
   - CI: `uv sync --frozen --all-packages --all-extras`, PYTHONPATH, add a worker job on the `bso_test` service, Node 20.
   - ruff: auto-fix src (31 fixable) and ratchet the rest; mypy as a non-blocking baseline with a count ratchet.
   - Remove the dev-DB default from `config.py` (M5).
   - Accept when a PR run on GitHub passes; that needs your push.
2. **M01-S1: identity ADR + threat model.**
   - Migration 0020: actor, membership and ownership columns. Legacy ownerless rows are quarantined and denied by default.
   - T25 with legacy fixtures.
3. **M01-S2: central policy service.**
   - Owner-or-steward checks on every write (H2).
   - Review role taken from the token, not the body (C2).
   - Remove default credentials (H1).
4. **M01-S3: read authorization.**
   - Scoped GETs, indistinguishable 404, withdrawn and consent gate on direct reads (C1, T09, T10 basic).
5. **M02-S2: dependency security.**
   - maplibre-gl ≥5.24.1 with map regression checks (C4, Q-11); pin the TiTiler digest; assess vite.
6. **M02-S3: admission.**
   - Auth + quota on `POST /search`; geometry/area validation before upstream calls (H6, T01, T08).
7. **Later:** M02-S4 lease fencing (T07); M01-S4 OIDC/BFF (after Q-09); C3 internal tile proxy in M04.

## 9. Proposed commits (local only; no push; stage exact paths, never `-A`)
Commit A (tooling) comes first, because commit B's docs refer to it.
- **Commit A — test isolation + tooling:**
  - `Makefile`, `.github/workflows/ci.yml`, `infra/docker-compose.test.yml`
  - `apps/api/tests/` (conftest + 12 test files), `worker/tests/` (conftest + `test_e04_claim.py`)
  - `.claude/settings.json`, `.claude/hooks/guard_git.py`, `.claude/hooks/trim_docker.py`
- **Commit B — docs + project memory:**
  - `CLAUDE.md`
  - `docs/architecture/` (40 files, 800K)
  - `docs/implementation/` (9 files incl. this report)
  - `docs/product/` (20 files, 6.1M; JPGs have no EXIF)
- **Kept out:**
  - `docs/fellowship-research/` (Q-12)
  - `docs/.env` (gitignored)
  - `challenge/` (personal résumé + RFP)
  - `apps/web/*.png` screenshots
  - `.claude/hooks/pre-m00/` (contains a Windows username; local backup only)
  - `.agents/`, `.impeccable/`, `.claude/{agents,commands,skills}`, `infra/.claude/`, `skills-lock.json`, `.claudeignore`
  - `apps/web/public/` (Q-10, separate decision)
- **Scans:** no secrets, emails or credentials matched in either commit. The only local-path hit is in the excluded `pre-m00/`.

## Review record
- Judge round 1 (independent subagent, same model): 2 major + 7 minor, all fixed or recorded (D-M00-8).
- Judge round 2 (Opus, post-fix diff): 2 major + 4 minor, all fixed and re-verified (D-M00-9). Two rounds done, matching the run's review config. No round 3 ran on the round-2 fixes; the self-tests and URL bypass matrix cover them.

# M02-S1 plan: reproducible CI (approved D-S1-1; implemented 2026-12-08, see PROJECT_STATE)

> Superseded detail: `--frozen` does **not** catch a stale lock; CI uses `uv sync --locked` (D-S1-8). Node is pinned to `24.23.0`, not `24` (D-S1-1).

**Objective.** Every push or PR runs a lockfile-exact, clean-checkout CI that installs, migrates, tests (API + worker), type-checks and builds the web app, and blocks **new** lint/type errors without hiding the existing debt. It also has a local CI-equivalent script, so results are reproducible before any push.
**DoD link:** M02 "CI default branch, API/web/worker checks". Supports T25 (migration round-trip). Guide G11/G16.

## Existing
- `.github/workflows/ci.yml`: API job (fails at install: `uv sync --package bso-api` installs no ruff/mypy/pytest, H3) and web job (Node 20).
- Triggers: push to `main` + PRs; it has **never run**.
- Local: `make test-db-up && make test` works (144 + 23). Web typecheck/build pass. Lint debt: ruff 36 (src) / 90 (tests); mypy 86.

## Gaps
Install failure; no worker job; no migration round-trip; no guard for new lint/type errors; Node 20 is EOL; uv and Python not pinned; tracked code references untracked `public/` assets (H4); no clean-checkout check; CI never runs on the working branch.

## Proposed changes (smallest complete set; no application code)
1. **CI install:**
   - `astral-sh/setup-uv` pinned to `0.13.13`.
   - New `.python-version` (`3.12`).
   - `uv sync --frozen --all-packages --all-extras`; lockfile unchanged, and `--frozen` fails if it drifts.
2. **DB + migrations:** keep the `bso_test` PostGIS service. Steps: `alembic heads` must show exactly 1 head; `upgrade head` → `downgrade base` → `upgrade head`; check the PostGIS extension.
3. **Tests:** API (`cd apps/api && pytest tests`) and **worker** (`cd worker && PYTHONPATH=src pytest tests`) in the same job against the service DB via `BSO_TEST_DATABASE_URL`. Reuse the Makefile targets where possible.
4. **Lint/type ratchet:**
   - New `scripts/lint_ratchet.py` (~60 lines, stdlib only) runs `ruff --output-format json` and `mypy`. It compares counts per (file, rule) against committed `ci/lint-baseline.json`.
   - It fails on any count above baseline (new debt) and prints the full existing debt.
   - `--update` only ever lowers the baseline.
   - The checks stay blocking; no `noqa` mass-insertion; no rules disabled.
5. **Web:**
   - New `.nvmrc` = **24** (LTS; all dependency engines allow ≥20; Node 20 is EOL; 25 is a non-LTS odd release). `setup-node` uses `node-version-file`.
   - `npm ci`, typecheck, build.
   - Install scripts stay as they are (esbuild binary).
6. **Runtime assets (Q-10):**
   - Commit `apps/web/public/assets/fonts/*.woff2` + `OFL.txt`.
   - New `scripts/check_public_assets.py` fails when a root-absolute asset path referenced in `apps/web/src` or `index.html` is missing from `public/`.
   - **Decision needed for `city-thumbnail.jpg`** (unknown provenance, H7):
     - **(a, default)** keep it uncommitted and list it in the script's explicit `KNOWN_MISSING` with a defect reference. Any *other* missing asset fails. Reported as a warning in every run.
     - **(b)** you confirm its provenance → commit it.
     - **(c)** remove its usages now (application change, pulls H7 forward from M03).
7. **Triggers:** add `push: branches: ['**']` and `workflow_dispatch`, so the working branch runs once you push. `concurrency` cancels superseded runs.
8. **Local CI-equivalent:** new `scripts/ci_local.sh`.
   - Runs `git clone` of HEAD into a temp dir (true clean checkout), then the same steps as CI against `make test-db-up`.
   - Prints each command with its exit code.
   - Used to verify before any push. It never touches the dev DB (guarded).

## Files
`.github/workflows/ci.yml`, `.python-version`, `.nvmrc` (repo root or `apps/web/`), `scripts/lint_ratchet.py`, `ci/lint-baseline.json`, `scripts/check_public_assets.py`, `scripts/ci_local.sh`, `apps/web/public/assets/fonts/*` (5 files), `Makefile` (an optional `ci-local` target), docs.
No API/schema changes. No dependency version changes. No migration changes.

## Security of CI itself
- Workflow-level `permissions: contents: read`; no secrets needed.
- Third-party actions (`actions/checkout`, `setup-node`, `astral-sh/setup-uv`) pinned to full commit SHAs, with the version in a comment.
- `pull_request` only, never `pull_request_target`.

## Risks
- A baseline can entrench debt. Mitigation: it is committed and visible, it only goes down, and each run prints it.
- Node 24 vs local 25: verified by running `npm ci` + build under Node 24 (installed via nvm, user-level).
- GitHub cannot be claimed green until you push and a workflow genuinely runs.

## Test plan (evidence recorded in PROJECT_STATE)
1. `scripts/ci_local.sh` passes on a clean clone: uv sync frozen, migration round-trip, 144 API + 23 worker tests, ratchet, Node-24 `npm ci`, typecheck, build, asset check.
2. **Negative tests**, each run on a temp copy and each expected to exit non-zero:
   - inject one new ruff error → ratchet fails;
   - one new mypy error → fails;
   - reference a missing `/assets/x.png` → asset check fails;
   - drift `uv.lock` → `--frozen` fails;
   - ratchet fails closed: ruff or mypy crashing, or unparseable output → non-zero (never counted as 0 errors).
3. YAML validated. `actionlint` if available, otherwise a schema check.
4. Judge round (a different model) on the workflow and scripts.
5. After you push: record the actual GitHub run URL and result. Not before.

## DoD after this slice
M02 still partial. Remaining M02 items: admission/quotas (S3), fencing/worker bounds (S5), secrets (S2B), backup/restore drill (later).

## Open decisions for the owner
1. `city-thumbnail.jpg`: (a) known-missing allowlist [default], (b) provide provenance, or (c) remove usages now.
2. Node 24 LTS, OK?
3. CI on push to all branches, OK?
4. Local commits within the slice (needed: `ci_local.sh` clones HEAD), OK?
5. C5 placement (Q-16).

Implementation starts in a **fresh Claude Code session started inside `blind-spot-observatory/`**, so the project hooks are active.

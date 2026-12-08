# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch/HEAD:** `100x/bso-product-design` @ `88389aa` + uncommitted work · **Active module:** M00 done (engineering) → **awaiting owner approval** of the M01/M02 plan and the docs commit list

## Active task
M00 report delivered. The next session starts M02-S1 only after the owner approves.

## Recent decisions
- D-M00-3: uv 0.13.13 + Python 3.12.13 + `npm ci`, lockfiles unchanged.
- D-M00-4: tests isolated to the disposable `bso_test` DB with a fail-fast guard.
- D-M00-5: hooks ported; the git guard is stricter and fails closed.
- D-M00-6: no commits until the owner approves the file list.

## Affected files (uncommitted)
- Modified (tracked): `CLAUDE.md`, `Makefile`, `.github/workflows/ci.yml`, `apps/api/tests/conftest.py`, `worker/tests/conftest.py`, 12 `apps/api/tests/test_*.py`, `worker/tests/test_e04_claim.py`.
- New: `infra/docker-compose.test.yml`; `docs/implementation/{MASTER_IMPLEMENTATION_GUIDE,SESSION_HANDOFF,DECISION_LOG,M00_CAPABILITY_INVENTORY}.md`.
- Untracked but edited: `.claude/settings.json`, `.claude/hooks/{guard_git,trim_docker}.py`. Originals are verbatim in `.claude/hooks/pre-m00/*.orig`.
- New report: `docs/implementation/M00_REPORT.md`. `.100x/STATE.md` rewritten; the old one is in `.100x/archive/20261202-ui-run/`.
- Outside the repo: `../CLAUDE.md` (pointer to this repo).

## Unfinished work
1. Live hook check: restart Claude Code **in the repo root**, run `git push --dry-run no-such-remote-hooktest`, and expect it to be blocked (exit 2 message). Record the result in PROJECT_STATE.
2. Docs commit: waiting on the owner's approval of the file list below.
3. Q-01: merge the master prompt when the owner sends it; report contradictions; then close Q-01.
4. Q-06: research/release blocker; does not block engineering.

## Proposed commits
See [M00_REPORT.md §9](M00_REPORT.md): commit A (tooling) first, then commit B (docs + memory). Local only, no push.

## Exact next action
If the owner approves the commits, stage exactly the listed paths (`git add <paths>`, never `-A`) and commit locally. Then start the first approved slice from [M00_REPORT.md §8](M00_REPORT.md) (recommended: **M02-S1 CI green**): plan, owner approval, implement.

# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** `516ff3e` (M01-S2) + memory commit

## Active task
Owner batch (D-S1A-4): S1A ✅ → S2A ✅ → M01-S1 ✅ → M01-S2 ✅ (review running/pending) → **M01-S3 enforcement (next)** → M02-S2B → M02-S3 → M02-S4 → M02-S5 → `M01_M02_FOUNDATION_REPORT.md`. Do not start M03+.

## Last verified result
`make test` at `516ff3e`: 198 API + 23 worker passed; ratchet ruff 124 / mypy 85. Last clean-clone `make ci-local`: `bf7c41d` (exit 0). Re-run at the end of M01-S3.

## Exact next action (M01-S3)
1. Move the per-router `get_db` into one shared dependency (`bso/db/session.py`).
2. Wire `bso.policy` into every router:
   - Investigation-scoped GET/POST/PATCH use `require_investigation(db, actor, id, need)`.
   - Contributions use `require_contribution`.
   - Lists add `policy.investigation_visible()` / `contribution_visible()` in SQL, with `**policy.params(actor)`.
   - Open GETs take an optional actor (guest = None), so a guest sees nothing private.
   - `submit_review` uses `policy.reviewer_role` (drop `body.reviewer_role`, `extra="forbid"`).
   - Consent, withdrawal and evidence-link writes on a contribution use `need="own"`.
3. Write a route-inventory test that walks `app.routes`; each route needs an access class.
4. Adversarial API tests: direct id, lists, child-by-parent, provenance/graph, horizontal and vertical.
5. Fix test fixtures: tests act as non-steward owners. Never weaken the policy to make a test pass.

## Blockers / owner items
- Remote GitHub Actions and actionlint: pending owner push (D-S1-11). Do not claim remote CI.
- Truncated section 4 of the S1A approval: ask the owner whether more followed.
- Toolchain: `source ~/.nvm/nvm.sh && nvm use 24.23.0` before `make ci-local`.
- **Local dev:** the API now needs `BSO_ENV` (and `DEV_AUTH_ENABLED=true` for username sign-in) in `.env` or the environment; see `.env.example`. Compose already sets them.

## Known product limitations (recorded)
Copernicus thumbnails disabled (D-S1A-2). Web token in `localStorage` until the M01-S4 session cookie. Dev sign-in is username-only (dev/test).

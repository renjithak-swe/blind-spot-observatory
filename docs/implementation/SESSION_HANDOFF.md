# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** S2A closed at `bf7c41d`; memory commits follow (`git log -3`)

## Active task
Owner batch (D-S1A-4): S1A ✅ → S2A ✅ → **M01-S1 identity and ownership (next)** → M01-S2 → M01-S3 → M02-S2B → M02-S3 → M02-S4 → M02-S5 → `M01_M02_FOUNDATION_REPORT.md`. Do not start M03+.

## Last verified result
`make ci-local` at `bf7c41d` (clean clone, Node 24.23.0 via `nvm use`): exit 0. 144 API + 23 worker tests, ratchet ruff 133 / mypy 86, 0 npm vulnerabilities, 18 e2e passed. Python OSV: 0 advisories across 100 packages.

## Exact next action
1. Write `docs/implementation/M01_PLAN.md` and commit it before any code. Design notes:
   - The principal is a verified `(issuer, subject)`; role and status come from the DB, never from the token.
   - Tables: `actor`, `actor_identity`, `actor_perspective`, `role_grant`, `investigation_membership`, `reviewer_assignment`.
   - Nullable `owner_actor_id` on records users write (investigation, contribution, annotation, proposal, review). Investigation `visibility` defaults to private. Legacy NULL owner means quarantined (global steward only); NULL never matches a public branch.
   - Dev/test username-only login, enabled by an explicit flag. Production refuses to start with that flag or a weak JWT secret. Remove the static passwords (H1).
   - The 404 contract: hidden → 404 identical to missing; visible but not permitted → 403. Lists use one shared SQL visibility predicate.
   - A route-inventory test walks `app.routes` and fails on any route without an access class.
   - Legacy-data check inside the `migrate-roundtrip` target: upgrade 0019 → insert legacy rows → head → assert.
   - OIDC/BFF stays **Blocked** (A19, M01-S4 after IdP selection).
2. Implement M01-S1, then S2 (policy module + matrix tests), then S3 (wire it in). When tests break, fix fixtures, never policy.

## Blockers / owner items
- Remote GitHub Actions and actionlint: pending owner push (D-S1-11). Do not claim remote CI.
- Truncated section 4 of the S1A approval ("Avoid a simplistic string-count rat…"): ask the owner whether more followed.
- Toolchain: `ci_local.sh` needs `source ~/.nvm/nvm.sh && nvm use 24.23.0` first (the default shell node is v25).

## Known product limitations (recorded)
Copernicus thumbnails disabled (301 redirect; D-S1A-2). Web token in `localStorage` until the M01-S4 session cookie.

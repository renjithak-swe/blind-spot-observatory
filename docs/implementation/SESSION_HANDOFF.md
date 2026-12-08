# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** `61adabb` + the docs commit that closes the batch

## Active task
Owner batch D-S1A-4 has **finished**. All slices are done through M02-S5, and the report is `M01_M02_FOUNDATION_REPORT.md`. M01 and M02 are **not complete**; the remaining items are in report §3–§4 and need owner decisions. M03 is not started (batch scope boundary).

## Last verified result
`make ci-local` at `61adabb`: clean clone, exit 0, 0 failed steps (318 API + 61 worker, e2e 18, worker image check).

## Exact next action
Wait for the owner. Open owner decisions:
- OIDC provider;
- backups and signing;
- push, then remote CI and actionlint;
- read-only MinIO user for the tiler;
- image scanner;
- Copernicus credentials;
- ADR approvals (Q-13);
- epistemic class of derived products.

If approved, the next work is M03-S1 (report §19).

## Blockers / owner items
- Remote GitHub Actions and actionlint: pending owner push (D-S1-11). Do not claim remote CI.
- Truncated section 4 of the S1A approval: ask the owner whether more followed.
- Toolchain: `source ~/.nvm/nvm.sh && nvm use 24.23.0` before `make ci-local`.
- Owner decisions recorded in D-S2B-1: backups target/retention; image signing needs a registry.
- Optional: `docker builder prune` clears old local build layers that held `apps/api/.env` (never left the machine).

## Known product limitations (recorded)
Copernicus thumbnails disabled (D-S1A-2). Web token in `localStorage` until the M01-S4 session cookie. Dev sign-in is username-only (dev/test). S3 deferred residuals: DECISION_LOG D-M01-6. S2B open items: D-S2B-1.

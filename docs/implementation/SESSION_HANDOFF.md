# Session handoff

Overwrite this file at the end of every slice. Keep it short. History lives in PROJECT_STATE and DECISION_LOG.

**Updated:** 2026-12-08 · **Branch:** `100x/bso-product-design` · **HEAD:** `000cd5b` (M01-S3 review fixes) + memory commit

## Active task
Owner batch (D-S1A-4): S1A ✅ → S2A ✅ → M01-S1 ✅ → M01-S2 ✅ → M01-S3 ✅ → **M02-S2B infrastructure hardening (in progress)** → M02-S3 → M02-S4 → M02-S5 → `M01_M02_FOUNDATION_REPORT.md`. Do not start M03+.

## Last verified result
`make ci-local` at `000cd5b` (working tree, Node 24.23.0): exit 0. 230 API + 29 worker, ratchet ruff 66 / mypy 63, migrate-roundtrip (with the 0019 legacy seed and the 0021 backfill cases), web checks, 18 e2e.

## M02-S2B: done so far (`1359882`, `3ed8737`)
- API and worker: production refuses dev DB URL/localhost, dev object-storage keys, DEBUG; worker needs `BSO_ENV`.
- `/docs`, `/redoc`, `/openapi.json` are off in production.
- API and worker images: uv 0.13.13 pinned, `uv sync --locked`, run as uid 10001, code read-only (verified with `id` and `touch`).

## Exact next action (M02-S2B, remaining)
1. Compose: pin images by digest (postgis, minio, titiler `:latest`, python, node, nginx); add `read_only`, `cap_drop: [ALL]`, `security_opt: no-new-privileges`, memory/CPU/pids limits, health checks for api/worker, an internal network (db, storage, tiler not on the host in prod).
2. Credentials: move the compose dev passwords into `infra/.env.example` → `.env` (`${VAR:?}`), never defaults in prod; split `docker-compose.yml` (dev) and a `docker-compose.prod.yml` override that fails closed. Do not read real `.env` files.
3. CORS: check `main.py` (no wildcard with credentials); secrets in logs (`echo`, request logging).
4. Web image: nginx non-root (`nginxinc/nginx-unprivileged`), security headers.
5. Document what is evaluated but not verifiable here: backups, image provenance/signing, no provisioned prod environment.
6. Tests where possible (config refusals exist), Opus review, fixes, memory, `make ci-local`.

## Blockers / owner items
- Remote GitHub Actions and actionlint: pending owner push (D-S1-11). Do not claim remote CI.
- Truncated section 4 of the S1A approval: ask the owner whether more followed.
- Toolchain: `source ~/.nvm/nvm.sh && nvm use 24.23.0` before `make ci-local`.
- Local dev: run `make test-db-up` after pulling (migration 0021). API, migrate and worker all need `BSO_ENV`; compose now sets it for all three (the migrate service had lacked it since M01-S1).

## Known product limitations (recorded)
Copernicus thumbnails disabled (D-S1A-2). Web token in `localStorage` until the M01-S4 session cookie. Dev sign-in is username-only (dev/test). S3 deferred residuals: DECISION_LOG D-M01-6.

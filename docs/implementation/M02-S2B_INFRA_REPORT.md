# M02-S2B — Infrastructure hardening report

**Date:** 2026-12-08 · **Commits:** `1359882`, `3ed8737`, `8dd8339` (compose `BSO_ENV`), `86fa2f1`, `ff20c16`, review fixes `(next commit)` · **No Kubernetes. No production environment exists, so nothing here is verified against one.**

## Configuration: dev / test / prod

| Config | File | Fails closed how |
|---|---|---|
| dev | `infra/docker-compose.yml`, `.env.example` | dev credentials, all ports on 127.0.0.1 only |
| test | `infra/docker-compose.test.yml` (project `bso-test`, tmpfs) | conftest guard: DB name must end in `_test` (exit 4) |
| prod | `infra/docker-compose.prod.yml` (project `bso-prod`, never the dev project) + `infra/prod.env.example` (`prod.env` gitignored) | compose: every secret `${VAR:?}`; `make compose-check` renders the merged config and fails on dev values, published ports, writable roots or a shared project name (mutation-tested); app: `BSO_ENV=production` refuses dev auth, dev stewards, placeholder or short JWT secret, dev DB URL/localhost, dev storage keys, DEBUG (API and worker) |

`BSO_ENV` has no default in the API or the worker.

## Checklist

| Item | Status | Evidence |
|---|---|---|
| Demo/static credentials | **Partially implemented** | No passwords in the app since M01-S1. The app refuses dev DB URLs (which also covers a dev Postgres password, since the URL carries it), dev storage keys and `<placeholder>` URLs in production (tests, API + worker). **Not refused:** a dev `MINIO_ROOT_PASSWORD` (MinIO reads it, the app never sees it). Postgres reads `POSTGRES_PASSWORD` only on first init of an empty volume |
| Production JWT | **Verified (length and known placeholders only)** | ≥32 bytes, no `change-me`/`test-only` prefix. Randomness cannot be checked; the example says to generate it |
| Image pinning | **Verified** | All images by digest: compose, test compose, CI service, Dockerfile bases (python, node, nginx). uv pinned 0.13.13; `uv sync --locked`; `npm ci` |
| Ports | **Verified** | Dev: 127.0.0.1 only. Prod override: db, storage, tiler unpublished (`docker compose port db 5432` → none); API on 127.0.0.1:8000 for a host reverse proxy |
| Env defaults | **Verified** | See table above |
| Privileges | **Verified (app containers); partial (third-party)** | api/worker/migrate: uid 10001, `cap_drop: ALL`, `no-new-privileges`; web: nginx uid 101. db/storage/tiler (prod): `no-new-privileges`, memory and pids limits, no `cap_drop` (their entrypoints need setuid/chown; untested) |
| Read-only filesystems | **Verified (prod override, app containers)** | `ReadonlyRootfs=true`, `/tmp` tmpfs capped at 512m (it counts against memory). The worker's COG download has no byte cap yet (M02-S5 budgets); `touch /app/x` → read-only. Not in dev (file-sync writes into containers) |
| Resource limits | **Verified** | memory 512m/1g/2g, pids 256 (`docker inspect`). CPU limits not set: sizing needs real load (M02-S3) |
| Health checks | **Partial** | db, storage, api: yes. Worker: none yet; M02-S5 adds a heartbeat the check can read |
| Secrets in logs | **Verified (code read)** | No log call takes a token, secret or password; SQL echo (`DEBUG`) refused in production |
| Secrets in images | **Fixed and verified** | `apps/api/.env` was copied into local images (never pushed). Root `.dockerignore`; rebuilt images contain 0 `.env` files |
| CORS | **Verified (code read)** | No CORS middleware: browsers cannot call the API cross-origin. Same-origin through a proxy is the supported shape |
| Dev-only features | **Verified** | `/docs`, `/redoc`, `/openapi.json` and dev login → 404 with `BSO_ENV=production` (disposable stack) |
| Storage credentials | **Not implemented (documented)** | The prod keys must be a scoped MinIO user limited to `bso-products`, created once with `mc admin user add` and a bucket policy. Nothing creates it yet; using the root user would give the app root access |
| Network isolation | **Partial** | Prod override publishes nothing but the API. One compose network; splitting db/storage/tiler onto an internal network belongs with M02-S4 (tiler internal-only) |
| Web security headers | **Verified** | nosniff, frame DENY, referrer policy, permissions policy. **No CSP yet:** tile/basemap origins settle in M02-S4/M03 |
| Backups | **Not implemented** | Needs an owner decision on target and retention (postgres_data, minio_data). No provider chosen; not a paid service to add without approval |
| Image provenance/signing | **Not implemented** | Digests pin content; signing/SBOM need a registry and release process (no remote publication allowed) |
| Production deployment | **Blocked** | Owner restriction: no public deployment; no environment provisioned |

## Disposable production-shaped run (2026-12-08)
Project `bso-prodcheck` (overriding the file's `bso-prod`), generated throwaway secrets in the scratchpad (deleted after):
1. `config -q` without secrets → exit 1 (`required variable POSTGRES_PASSWORD is missing`).
2. `up --wait db api worker` → first run: migrate exit 1, *object storage credentials are the development defaults; refused in production* (fail-closed working; the override now passes the keys to migrate).
3. Second run → exit 0: migrate exited 0, api healthy, worker running without errors; `/health` 200, `/openapi.json` 404, `/docs` 404, dev login 404.
4. After the review fixes, the same with the storage and tiler profiles: all six services up (db, storage, api healthy; migrate exit 0), only the API published.
5. `down -v` on that project only.

The S3 path itself (upload, tile read) was not exercised: no scoped user exists, and the tiler is reworked in M02-S4.

## Review (Opus, read-only)
0 blocker, 2 major (the documented prod command reused the dev project and its database volume; storage credentials not covered), 7 minor (third-party containers unhardened, unbounded `/tmp`, `.playwright-cli` copied into the image, `<password>` placeholder accepted, SPA fallback served `index.html` for missing assets, no merged-config test, unused `object_storage_url`). All fixed or documented above; `object_storage_url` left (unused, harmless).

## Owner notes
- Local Docker build cache may still hold layers of the earlier images that included `apps/api/.env`. They never left this machine. `docker builder prune` clears them if wanted.

---
name: run-bso
description: Run, start, launch, screenshot or click through the Blind Spot Observatory app locally (Docker dev stack + Vite web UI on http://localhost:5173), sign in with a dev user and create an investigation via a Playwright driver. Use to see a UI or API change working in the real app, not the test suite.
---

# Run BSO (dev stack + web UI)

Paths are relative to the repo root. The stack is Docker compose (`infra/docker-compose.yml`:
db, api, storage, tiler, worker, plus one-shot migrate and storage-init). The UI is the Vite dev
server, which proxies `/api` to the API on `127.0.0.1:8000`. Agents drive it with
`.claude/skills/run-bso/driver.mjs`, which uses Playwright from `apps/web/node_modules`.
Verified on Linux, 2026-12-08.

## Prerequisites
- Docker with compose v2.
- Node 24.23.0 via nvm (`apps/web` was `npm ci`'d on Linux).
- `uv` (only for the tests).

## Start
```bash
docker compose -f infra/docker-compose.yml --profile storage --profile tiler up -d --build --quiet-pull --wait
docker inspect -f '{{.State.ExitCode}}' infra-migrate-1 infra-storage-init-1   # both must print 0
curl -s localhost:8000/health                # {"status":"ok","recovery_gate":"open"}
cd apps/web && source ~/.nvm/nvm.sh && nvm use 24.23.0 && \
  nohup npm run dev -- --host 127.0.0.1 --port 5173 --strictPort > /tmp/vite.log 2>&1 &
curl -s http://localhost:5173/api/v1/auth/session   # {"authenticated":false,"methods":{"oidc":false,"dev":true}}
```

## Run (agent path): the driver
From the repo root, with the stack and Vite up:
```bash
source ~/.nvm/nvm.sh && nvm use 24.23.0
node .claude/skills/run-bso/driver.mjs              # flow: dev sign-in -> create investigation -> its page
node .claude/skills/run-bso/driver.mjs shot /        # screenshot any path (here the landing page)
```
- Screenshots go to `/tmp/bso-run/` (set `OUT=` to change): `01-create-form.png` and `02-created.png`, or `page.png`. On failure it writes `failure.png` and exits 1.
- It also fails on any uncaught page error.
- **Look at the screenshots.**
- To reach other screens, extend the driver with new commands. Use `getByRole` / `getByPlaceholder` selectors, as `tests/e2e` does.

## Run (human path)
Open http://localhost:5173, type any name in **Dev username** at the bottom left, and click
**Dev sign in**. OIDC (Auth0) sign-in appears only when the `OIDC_*` variables are set
(`docs/implementation/AUTH0_SETUP.md`).

## Tests (not a substitute for running the app)
`make test-db-up && make test` (API + worker against the disposable `*_test` DB) ·
`cd apps/web && npx playwright test` (e2e on a production build).

## Gotchas
- **Never wait for `networkidle`.** The app keeps requests open, so Playwright's `networkidle` always times out after 30 s. Wait for visible content instead, e.g. `NEXT ACTIONS` on an investigation page.
- **ESM imports resolve from the file, not the working directory.** A driver outside `apps/web` cannot `import "@playwright/test"`. The driver uses `createRequire(apps/web/)`.
- **`up --wait` prints `container infra-storage-init-1 exited (0)`.** migrate and storage-init are one-shot services. Check their exit codes with `docker inspect`, as in Start.
- **Host port clashes.** The dev db publishes `127.0.0.1:5432`. A disposable check project (`bso-storagecheck`, `bso-drill-*`, via `infra/docker-compose.isolated.yml`) may hold it, and then `up` fails with `Bind for 127.0.0.1:5432 failed: port is already allocated`. Don't stop that check. Add an override instead: `printf 'services:\n  db:\n    ports: !reset []\n' > /tmp/dev-noport.yml`, then add `-f /tmp/dev-noport.yml` to the `up` command. The API reaches db over the compose network, so nothing else changes.
- **Restored databases answer 503.** If `/health` says `"recovery_gate":"closed"`, this database came from a backup restore. See `docs/implementation/BACKUP_RESTORE.md`; it is not a bug.
- **Investigation slugs are unique across all users**, and the form derives the slug from the title. Reusing a title shows "Error: slug is not available". The driver adds seconds and a random suffix.
- **"Imagery preview unavailable"** on the landing page is intentional: an honest placeholder, not a broken image.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `ERR_MODULE_NOT_FOUND '@playwright/test'` | Run the committed driver (it uses `createRequire`), and `npm ci` in `apps/web` |
| `page.waitForLoadState: Timeout 30000ms exceeded` | Replace the `networkidle` wait with an element wait |
| Driver times out waiting for the title; `failure.png` shows "slug is not available" | Use a unique title (the committed driver does) |
| `Bind for 127.0.0.1:5432 failed` | Use the no-port override in Gotchas |

**Origin gotcha:** the API accepts browser writes only from `PUBLIC_BASE_URL` (default `http://localhost:5173`). If the web app is served on 4173, start the API with `PUBLIC_BASE_URL=http://localhost:4173`, or handoff/login return `Origin check failed`.

# M01 + M02 Foundation Report

Date: 2026-12-08 · Branch `100x/bso-product-design` · Batch approval D-S1A-4 · Nothing pushed.
Status words follow the owner's scale: **Verified** (executed evidence), **Implemented but unverified**, **Partially implemented**, **Not implemented**, **Blocked**, **Not applicable** (with reason). Engineering, scientific, participant, governance and deployment status are kept separate. A test is cited only if it ran and exited 0.

## 1. Executive summary

- **Engineering foundation: substantially in place, not complete.** Every API route is deny-by-default behind one policy module. Hidden objects answer the same 404 as missing ones. Compute work is admitted against budgets before any provider or asset I/O. Raster tiles flow only through an authorized API endpoint to an internal TiTiler with no egress. The worker now executes jobs; it previously only slept. It claims, leases, fences, retries, cancels, recovers, enforces resource limits and publishes under the fence with provenance. The engine is verified by integration tests with test operations. The shipped stack was run once end to end (§12). **No production NDVI job has succeeded anywhere yet**: it needs fetchable band assets and an AOI.
- **M01 is not complete.**
  - Real OIDC/BFF login is not implemented. The identity seam is ready, but choosing a provider is an owner decision.
  - Exports and aggregate paths do not exist yet.
  - Consent semantics need participant agreement.
- **M02 is not complete.**
  - CI has never run on GitHub; that is pending the owner's push.
  - Whole-scene experiments without an AOI are now refused at creation (pixel budget sized to the worker). The current web processing form sends no AOI, so it needs an AOI step (M05).
  - Backup/restore and the withdrawal-ledger check before serving are not implemented.
  - Limits are not benchmarked.
- **Participant-facing release stays blocked.** See §17.

## 2. Completed slices and commit hashes

| Slice | Commits | Content |
|---|---|---|
| M02-S1 | `c652153`, `aa8b085`, `9f5ca0b`, `1477823`, `84e43f6` | CI workflow, lint ratchet, local CI |
| M02-S1A | `64cbd36`, `e918d98`, `7a0bb5d`, `c529e89`, `37b7db6` | C5 stored-XSS fix, thumbnail policy, Playwright, sink guard |
| M02-S2A | `c95630a`, `bf7c41d` | MapLibre 5.24.1 / vite 6.4.6, Node 24, smoke e2e |
| M01-S1 | `edbf7cf`, `f067706` | application-owned identity, grants, ownership (0020) |
| M01-S2 | `516ff3e`, `a9aadeb` | central policy + matrix tests |
| M01-S3 | `9fa1304`, `ee8da9e`, `000cd5b` | policy on every route, access inventory, version-scoped evidence (0021) |
| M02-S2B | `1359882`, `3ed8737`, `8dd8339`, `86fa2f1`, `ff20c16`, `b14a031` | fail-closed prod config, digest-pinned non-root images, compose-check |
| M02-S3 | `ee1fcde`, `563f4ce`, `05e70eb`, `5cca754`, `fdedb70` | compute admission (0022), paging |
| M02-S4 | `b1b9450`, `177d3cc`, `1168cf1` (review fixes) | SSRF guard, internal-only raster delivery |
| M02-S5 | `1168cf1`, `61adabb` (review fixes) | worker reliability engine |
| Docs | `f921cd3`, `aa9b000`, `fea1a73`, and the commit adding this report | memory, ledger, decisions |

Two commits went in with a failing check: `1359882` (ratchet) and `ee1fcde` (a flaky test). Both were fixed forward, not amended (D-M01-7), and commit gates now use real exit codes.

## 3. M01 Definition of Done mapping

| Criterion | Status | Evidence |
|---|---|---|
| OIDC/BFF login | **Implemented and verified against a synthetic issuer**; real Auth0 tenant **not yet verified** (owner step) | M01-S4 `7b01ed2` + review fixes `31cce48`, `578acf0` (D-F-1). Authorization Code + PKCE, state/nonce, RS256 ID-token validation, JWKS rotation, server-side sessions (`__Host-`, HttpOnly, Secure), rotation, idle/absolute expiry, revocation, logout, `disable-actor`, CSRF + Origin, safe return URLs; (iss, sub) → actor, no email, no claim-based roles. `test_m01_oidc.py` (48), e2e `session.spec.ts`; mutations killed. Owner guide `AUTH0_SETUP.md`; free-plan limits, MFA, recovery, privacy/DPA open before participant release |
| Actor, membership, scoped review access | **Verified** | 0020; `test_m01_access.py`; D-M01-1..6 |
| Centralized policy checks | **Verified** | `bso/policy.py`. `test_every_route_has_an_access_class` fails on any unclassified route (62/62 classified, §6) |
| Legacy ownerless data quarantined | **Verified** | NULL-owner rows are never auto-assigned (D-M01-2); `scripts/check_legacy_quarantine.py`; the 0021 backfill fails closed |
| Two accounts, guest, reviewer across direct reads/writes | **Verified** | Generic sweeps: outsiders and guests get 404 "Not Found" on every private GET and 401 on guest writes; viewers get 403 on writes |
| ... across exports, graph, tiles, aggregates | **Partially implemented** | Graph (provenance trace) and tiles are covered by the inventory and `test_m02_tiles.py`. Exports and aggregates do not exist yet (Not applicable until built; their routes will be forced through the inventory test) |
| Hidden objects return indistinguishable 404s | **Verified** | Same body as a missing id. Tiles included, with `no-store` on errors |
| Consent and parent scope enforced server-side | **Partially implemented** | Parent-scope and same-investigation link checks are verified (M01-S3). Consent fields exist on contributions, but consent *semantics* need participant agreement (release condition) |
| Restricted assets via authenticated delivery, not public presigned URLs | **Verified** for derived rasters | Tiles only through `GET /processing-experiments/{id}/tiles/...` (policy-checked, `private, no-store`). No presigned URLs exist. Dev MinIO still publishes on 127.0.0.1 (dev only; prod publishes nothing) |
| Evidence: migration report, access matrix, adversarial tests, policy ADR | **Verified** (matrix, tests, migrations 0020–0025); ADR statuses set by the owner (D-F-7: A09, A19 accepted with validation conditions) | ADR-004 superseded by D-M01-3 / R2; Auth0 recorded under A19 |
| Release condition: consent and role semantics agreed | **Blocked** (participants, owner) | Not an engineering task |

**M01 verdict (updated 2026-12-08, D-F-1): not complete.** OIDC is implemented and verified against a synthetic issuer; open: real-tenant verification (owner), exports/aggregates (not built), consent and role semantics (participants).

## 4. M02 Definition of Done mapping

| Criterion | Status | Evidence |
|---|---|---|
| CI on the actual development branch: API, worker, frontend build, migrations | **Partially implemented** | `ci.yml` covers all four. `make ci-local` passes from a clean checkout (§14). **Never run on GitHub**: pending the owner's push; no remote run is claimed |
| Secrets externalized | **Verified** | Prod compose demands every secret (`${VAR:?}`); compose-check renders the config without secrets and fails; images contain no `.env` (checked) |
| Geometry budget | **Verified** | vertices, area (per-part orientation), depth, finite ordinates (`test_m02_admission.py`) |
| Raster-window budget | **Verified** | pixel budget before the experiment insert; unknown footprint counts as a full scene |
| Input-byte budget | **Verified** | 1 MiB body cap (chunked and lying headers too); 400 MiB download cap; RLIMIT_FSIZE in the child |
| Queue budget | **Verified** | 5 active per actor, 50 total, under one global advisory lock (24 h window shortcut, D-S3-1c) |
| Concurrency budget | **Verified** | upstream provider slots, tiler slots (non-blocking 503); a worker runs one job at a time |
| Wall-clock budget | **Verified** | provider deadline (slot held until the thread ends); worker child wall timeout; tiler 15 s |
| Atomic reservation and idempotency | **Verified** | advisory lock + ON CONFLICT; idempotency scoped per experiment (0022); concurrent claim test |
| Lost leases, worker crash, retry simulated | **Verified** | `worker/tests/test_m02_s5_reliability.py` (§12) |
| Stale attempts cannot publish canonical objects | **Verified** | fenced publish raises StaleLease and rolls back; attempt-scoped object paths; tests for a late publish, failure report and heartbeat |
| Restore a backup and verify the withdrawal ledger before serving | **Verified (local)** | `scripts/backup.py` + fail-closed recovery gate (D-F-2, D-F-11, D-F-13). Drill run 4, 2026-12-08: 0 failed checks. The restored system answers 503 until reconciled with an export newer than the backup; a withdrawal made after the backup is honoured. Backup signing and off-site copies remain owner decisions (D-S2B-1) |
| Evidence: CI run | **Blocked** (owner push) | local CI only |
| Evidence: concurrency tests | **Verified** | |
| Evidence: resource benchmark | **Not implemented** | limits are provisional (release condition) |
| Evidence: timed restore record | **Verified (local)** | backup 0.7 s (0.4 MB); restore to a closed gate 17.1 s; to serving 32.2 s ([BACKUP_RESTORE.md](BACKUP_RESTORE.md), PROJECT_STATE ledger) |
| Release condition: no persistent guest jobs | **Verified** | job and experiment writes require an actor (inventory class `write`) |
| Products never overwritten (owner item 3) | **Verified (real MinIO)** | worker uploads with `If-None-Match: *` (412 on an existing key) and the bucket is versioned; storage check and probe-only run, 2026-12-08 |
| Request transaction committed before the response | **Verified** | `5cc40ad` + `test_m02_commit_before_response.py` (found by drill run 2) |

**M02 verdict: not complete** (remote CI, which needs the owner's push; resource benchmark). Backup/restore with the withdrawal ledger is verified locally (2026-12-08).

## 5. Current identity and authorization architecture

- **Principal:** a verified token (iss, sub, aud=`bso-api`) maps to an application-owned actor. The token carries no roles. Actor status and STEWARD grants are read from the DB on every request (D-M01-1). Dev login is username-only and refused in production.
- **Membership:** OWNER/EDITOR/VIEWER per investigation, plus reviewer assignments. Withdrawal decisions belong to stewards.
- **Policy (`bso/policy.py`):**
  - Deny by default, with one SQL predicate per resource kind, shared by lists and lookups.
  - Hidden objects get 404 "Not Found", identical to missing ones. Visible but not permitted gets 403.
  - Evidence versions are scoped per investigation (`investigation_evidence_version`, 0021), and cross-investigation references are refused with 422.
- **AI** has no role in authorization.

## 6. Endpoint access-policy inventory

Generated from `app.openapi()` and the `INVENTORY` in `apps/api/tests/test_m01_access.py`. The test fails if any route is unclassified.

**Classes:**
- **public:** anyone.
- **visible:** readable when the investigation is visible to the caller; otherwise the same 404 as a missing object.
- **write:** owner or EDITOR.
- **owner:** owner only.
- **reviewer:** active reviewer assignment.
- **steward:** global steward.
- **authenticated:** any signed-in actor.

| Method | Path | Access class |
|---|---|---|
| POST | `/api/v1/auth/token` | public |
| GET | `/api/v1/claims/{claim_id}` | visible |
| POST | `/api/v1/claims/{claim_id}/evidence` | write |
| POST | `/api/v1/comparison-assessments` | write |
| GET | `/api/v1/comparison-assessments/{assessment_id}` | visible |
| GET | `/api/v1/comparison-assessments/{assessment_id}/disagreements` | visible |
| POST | `/api/v1/comparison-assessments/{assessment_id}/disagreements` | write |
| POST | `/api/v1/contributions` | write |
| GET | `/api/v1/contributions/{contribution_id}` | visible |
| POST | `/api/v1/contributions/{contribution_id}/consent` | owner |
| GET | `/api/v1/contributions/{contribution_id}/evidence-links` | visible |
| POST | `/api/v1/contributions/{contribution_id}/evidence-links` | owner |
| GET | `/api/v1/contributions/{contribution_id}/reviews` | visible |
| POST | `/api/v1/contributions/{contribution_id}/reviews` | reviewer |
| PATCH | `/api/v1/contributions/{contribution_id}/status` | steward |
| POST | `/api/v1/contributions/{contribution_id}/withdrawal` | owner |
| GET | `/api/v1/disagreements/{disagreement_id}` | visible |
| POST | `/api/v1/disagreements/{disagreement_id}/claim-links` | write |
| GET | `/api/v1/discovery/providers` | public |
| POST | `/api/v1/discovery/search` | public |
| GET | `/api/v1/evidence-versions/{version_id}` | visible |
| GET | `/api/v1/evidence-versions/{version_id}/limitations` | visible |
| GET | `/api/v1/evidence-versions/{version_id}/sensor-passport` | visible |
| GET | `/api/v1/evidence/{evidence_id}` | visible |
| GET | `/api/v1/evidence/{evidence_id}/versions` | visible |
| GET | `/api/v1/investigations` | visible |
| POST | `/api/v1/investigations` | authenticated |
| DELETE | `/api/v1/investigations/{investigation_id}` | owner |
| GET | `/api/v1/investigations/{investigation_id}` | visible |
| GET | `/api/v1/investigations/{investigation_id}/annotations` | visible |
| POST | `/api/v1/investigations/{investigation_id}/annotations` | write |
| POST | `/api/v1/investigations/{investigation_id}/aoi` | write |
| GET | `/api/v1/investigations/{investigation_id}/claims` | visible |
| POST | `/api/v1/investigations/{investigation_id}/claims` | write |
| GET | `/api/v1/investigations/{investigation_id}/comparison-assessments` | visible |
| GET | `/api/v1/investigations/{investigation_id}/contributions` | visible |
| GET | `/api/v1/investigations/{investigation_id}/evidence` | visible |
| POST | `/api/v1/investigations/{investigation_id}/evidence` | write |
| GET | `/api/v1/investigations/{investigation_id}/limitations` | visible |
| GET | `/api/v1/investigations/{investigation_id}/processing-jobs` | visible |
| GET | `/api/v1/investigations/{investigation_id}/proposals` | visible |
| GET | `/api/v1/investigations/{investigation_id}/questions` | visible |
| PATCH | `/api/v1/investigations/{investigation_id}/status` | write |
| POST | `/api/v1/limitations` | write |
| GET | `/api/v1/limitations/{limitation_id}` | visible |
| GET | `/api/v1/limitations/{limitation_id}/evidence-links` | visible |
| POST | `/api/v1/limitations/{limitation_id}/evidence-links` | write |
| POST | `/api/v1/processing-experiments` | write |
| POST | `/api/v1/processing-experiments/{experiment_id}/jobs` | write |
| GET | `/api/v1/processing-experiments/{experiment_id}/manifest` | visible |
| GET | `/api/v1/processing-experiments/{experiment_id}/tiles/{z}/{x}/{y}.png` | visible |
| GET | `/api/v1/processing-jobs/{job_id}` | visible |
| POST | `/api/v1/processing-jobs/{job_id}/cancel` | write |
| POST | `/api/v1/proposals` | write |
| GET | `/api/v1/proposals/{proposal_id}` | visible |
| PATCH | `/api/v1/proposals/{proposal_id}/status` | steward |
| GET | `/api/v1/provenance/claim/{claim_id}` | visible |
| POST | `/api/v1/provenance/derived-from` | write |
| GET | `/api/v1/provenance/evidence-version/{version_id}` | visible |
| GET | `/api/v1/withdrawals/{withdrawal_id}` | visible |
| PATCH | `/api/v1/withdrawals/{withdrawal_id}` | steward |
| GET | `/health` | public |

62 operations.

## 7. Security findings and remediation status

| Finding | Severity | Status |
|---|---|---|
| C5 stored XSS (contributor HTML) | critical | **Fixed** S1A (`64cbd36`), sink guard in CI |
| Evidence versions visible across investigations sharing a scene | major | **Fixed** M01-S3 (0021) |
| `apps/api/.env` copied into the API image (local only) | major | **Fixed** (`.dockerignore`). Old build layers may remain locally (`docker builder prune`) |
| Prod command reused the dev project and DB volume | major | **Fixed** S2B (`name: bso-prod`) |
| AOI area cap bypassed by opposite windings | major | **Fixed** `fdedb70` |
| Provider calls without an overall deadline | major | **Fixed** `fdedb70` |
| SSRF: private IPs via IPv6 forms, DNS rebinding, unchecked redirects in the worker | major | **Fixed** `b1b9450` (global-only, pinned connect, per-hop checks) |
| TiTiler published on :8080, any URL renderable by the browser | critical (deployment gate) | **Fixed** `177d3cc` (internal network, API proxy). Isolation measured (§11) |
| Tile requests held DB connections | major | **Fixed** `1168cf1` |
| VRT input lets GDAL fetch internal URLs | major | **Fixed** `1168cf1` (GTiff-only open, mutation-tested) |
| Worker publication could commit a stale manifest; could never succeed | major (correctness) | **Fixed** `1168cf1` |
| Most write routes have no rate limit | minor | **Open** (bounded by body cap and auth; D-S3-1g) |
| Tiler uses the read-write S3 key; writable root in prod | minor | **Open** (needs a read-only MinIO user; D-S4-2) |
| S5 review findings | — | see §12 |

## 8. Dependency vulnerability status (checked 2026-12-08, this session)

- **npm** (`apps/web`): `npm audit` exit 0, **0 vulnerabilities**.
- **Python** (`uv.lock`, 100 pinned packages): OSV `querybatch` found **0 advisories**. The control query, jinja2 2.10, returned 12, so the method works. Only package names and versions were sent.
- **Images:** pinned by digest (python 3.12-slim, postgis, minio, titiler 2.5.1, node, nginx-unprivileged). Image CVE scanning is **Not implemented** (no scanner configured; owner decision on tooling).

## 9. Infrastructure and deployment restrictions

**Three configurations:**
- **Dev:** loopback ports, dev credentials.
- **Test:** the disposable `bso-test` project with tmpfs; conftest refuses any database not named `*_test`.
- **Production override:** `docker-compose.prod.yml`, project `bso-prod`. Every secret is required, and only the API is published, on 127.0.0.1. API, worker and migrate run with a read-only root, non-root uid 10001, cap_drop ALL, no-new-privileges, and pids and memory limits. Docs and OpenAPI are off. Dev auth is off.

**Enforcement:** `make compose-check` asserts all of this, including the tiler's internal-only networks.

**Restrictions:**
- No deployment has happened.
- Public deployment stays forbidden while any condition in §17 holds.
- Backups, signing, TLS termination and a reverse proxy are undecided (owner).

## 10. Compute admission controls and remaining capacity validation

**Controls (`bso/admission.py`, D-S3-1):**
- Body cap.
- AOI validation (vertices, area, depth, finite values, polygonal where needed).
- Date span.
- Token buckets per actor, or per peer address, with IPv6 peers grouped per /64. Forwarding headers are never trusted.
- Upstream provider slots and an overall provider deadline.
- Pixel budget (5e7 at a nominal 10 m grid, sized to the worker's 1.5 GiB child limit; a cost bound, not effective resolution).
- Job quotas.
- Per-experiment idempotency.
- Operation allowlist.
- Paged lists.

**Remaining validation:**
- All limits are in-process. That is correct for the single API instance; a second instance needs a shared store first.
- No limit is benchmarked (M02 release condition).
- The 24 h quota window should be removed once a deployed worker is shown to finish jobs.

## 11. Raster-delivery security architecture

**Request path:** browser → `GET /api/v1/processing-experiments/{id}/tiles/{z}/{x}/{y}.png` (Bearer token added by MapLibre `transformRequest`, same-origin `/api/` only).

**API steps:**
1. Policy check, using the same 404 as missing objects.
2. Read the object URI from the latest SUCCEEDED manifest. Only `s3://<products_bucket>/…tif` is accepted, otherwise 502 and no tiler call.
3. Release the DB session.
4. Take a tiler slot, or answer 503 with Retry-After.
5. Ask TiTiler with fixed parameters.
6. Relay only `image/png`. A 404 from the tiler becomes 204.
7. Mark every answer `private, no-store` with `Vary: Authorization`.

**TiTiler isolation:**
- TiTiler sits only on the `tiles` network (`internal: true`), with storage and the API. It publishes no port.

**Measured in a disposable project:**

| Check | Result |
|---|---|
| Host → `:8080` | refused |
| `tiles` network → tiler | 200 |
| Default network → tiler | name does not resolve |
| `tiles` network → internet | DNS fails |
| `tiles` network → raw IP | network unreachable |
| GDAL with a remote URL | fails |
| `tiles` network → storage | 200 |
| A real COG in MinIO through the shipped tiler config | 200 `image/png`; out of bounds 404 |

**Browser side:** the e2e test asserts the browser never requests `:8080`, `s3://` or `/cog/`.

**Full path API → tiler → MinIO in the shipped stack** (disposable project, a real COG, an authorized owner):

| Request | Result |
|---|---|
| Owner, in bounds | 200 `image/png` with `private, no-store` |
| Guest | 404 |
| Out of bounds | 204 |

**Not done (M04):** per-asset access policies for restricted *source* imagery; there is no delivery path for source imagery at all.

## 12. Worker reliability and concurrency guarantees

**Guarantees (D-S5-1):**
- At-least-once delivery over the Postgres queue.
- Claims are atomic (`FOR UPDATE SKIP LOCKED`), with a new lease generation and a new attempt row each time.
- The heartbeat renews the lease on its own pooled connection. The attempt stops when the lease is lost, when the database is unreachable for longer than a lease, or when a cancel is requested.
- All state writes are fenced under the job row lock, so stale workers cannot complete, fail, extend or publish.
- Retries back off exponentially until `max_attempts`. A worker that keeps dying ends in ATTEMPTS_EXHAUSTED.

**Containment:**
- Operations run in a child process with memory, CPU and file-size limits, a wall timeout, and no credentials.
- Each attempt gets its own temp directory, always removed.
- Artifacts go to `jobs/<job>/<attempt>/`, checked by size and sha256.

**Publication:** the fenced transaction writes the manifest, the derived evidence version, its investigation link, `derived_from_link` for every input, and `derived_product`. `scientific_validation` is recorded as NOT_ASSESSED (invariant 3).

**Integration tests** (real test DB): competing workers, expired lease recovery, lost lease mid-run, stale heartbeat/failure/publish, DB outage longer than the lease, terminated DB backends, retry exhaustion, poison job, partial upload, publication rollback, memory/time/file-size limits, cancel (running and queued), no credentials in the child, temp cleanup.

**Storage faults** are simulated through a local double.

**Shipped stack, run once in the disposable `bso-prodcheck` project** (dev compose with storage and tiler, then `down -v`):

| Check | Result |
|---|---|
| Health | 200 |
| `storage-init` creates `bso-products` | exit 0. Before this batch nothing created the bucket, so every upload would have failed |
| The real `python -m bso_worker.main` claims a `sentinel2_ndvi` job with no snapshot | records FAILED METADATA_MISSING on the job and its attempt |
| SIGTERM | clean stop, exit 0 |

**Implemented but unverified:**
- A successful `S3Storage` upload with a real product.
- A real NDVI run on Sentinel-2 data.

**Observability:** structured logs only. Metrics are **Not implemented**.

**Independent review of `1168cf1`** (Opus, read-only): 1 blocker, 6 major, minor items. The reviewer judged the fencing sound. Fixed in `61adabb`:

| Finding | Fix |
|---|---|
| **B1** The image could not import rasterio (libexpat) | Installed; `make worker-image-check` now runs in ci-local |
| **M1** Admitted jobs the worker could not finish | Scratch on a volume; child memory below the container limit; pixel budget 5e7 |
| **M2** A late cancel was recorded as a lost lease | Now recorded as CANCELLED |
| **M3** The child kept running after worker stop | The process group is killed; mutation-tested |
| **M4** Deterministic publish errors were not recorded | Recorded as PUBLICATION_ERROR |
| **M5** A hung renewal could freeze the worker | Renewals time out; pool `command_timeout` |
| **M6** Incomplete provenance and an overstated integrity flag | Inputs, checksums, baseline, AOI version and software versions recorded; flags renamed |

Open minors:
- Lease times use the worker's clock, not the DB's. Fencing keeps this safe.
- A SIGTERM still consumes an attempt.
- `try_claim` finalises at most 20 rows per pass.
- Orphaned attempt objects are never cleaned up.
- A RUNNING job cancelled while no worker runs stays CANCEL_REQUESTED until a worker starts.
- The derived product's epistemic class is an owner/M05 decision.

## 13. Database migration evidence

- Alembic head is **0022**. Migrations 0001–0022 apply cleanly. `make migrate-roundtrip` (upgrade → downgrade base → upgrade) exits 0 in CI-local.
- **0020** (identity), **0021** (version scoping) and **0022** (job admission) refuse destructive downgrades unless `BSO_ALLOW_DESTRUCTIVE_DOWNGRADE=1` is set (test DB only). The 0022 downgrade renames reused keys and never deletes jobs.
- The 0021 backfill fails closed for ambiguous links, as checked by `scripts/check_legacy_quarantine.py`.

## 14. Final clean-checkout and local CI results

`make ci-local` at **`61adabb`**: a clean `git clone --no-local` into `/tmp/bso-ci.nLv4Ae/src`, run with Node 24.23.0. Result: **exit 0, 0 failed steps**.

| Step | Result |
|---|---|
| `uv sync --locked` | 0 |
| Test DB recreated | 0 |
| `make migrate-roundtrip` (0001 → 0022 → base → 0022) | 0 |
| `make test` | 0 (318 API + 61 worker passed) |
| `make ratchet` | 0 (ruff 45 / mypy 55, never raised) |
| `make compose-check` | 0 |
| `make worker-image-check` | 0 (GDAL 3.12.2) |
| `make web-check` (typecheck + build) | 0 |
| Asset check | 0 |
| HTML-sink guard | 0 |
| Playwright e2e | 0 (18 passed) |
| Clean tree after the run | 0 |

**GitHub Actions has never run** for this branch. Nothing is pushed, and no remote CI result is claimed.

## 15. Known technical debt

- Lint baseline: ruff 45, mypy 55 existing errors (down from ruff 66 / mypy 63 at `b14a031`). The ratchet forbids increases.
- Every `shortcut:` comment is listed by `ponytail-debt`. The main ones:
  - the 24 h quota window;
  - the in-process limits;
  - no lifecycle rule for orphaned attempt objects;
  - S3 storage verified by size and a metadata hash only, not re-hashed;
  - metrics.
- The web processing form sends two inputs, so its NDVI jobs fail with INPUT_COUNT_UNSUPPORTED until M05 defines multi-scene operations.
- Copernicus band assets are `s3://` and need credentials (INPUT_NOT_FETCHABLE).

## 16. Outstanding collaborative and scientific decisions

**Owner decisions:**
- OIDC provider (M01).
- Backups and signing (D-S2B-1).
- ADR approval status (Q-13).
- GitHub push and remote CI (D-S1-11).
- Read-only MinIO user for the tiler.
- Image scanning tool.
- Credentials for Copernicus band access.

**Participant decisions:** consent and role semantics (M01 release condition); pilot site and question, ethics, recruitment and reviewer authority (Q-06).

**Scientific decisions (M05):**
- epistemic class of derived products (currently EMPIRICAL);
- NDVI styling and rescale;
- multi-scene operations;
- cloud-mask policy semantics;
- scientific validation of outputs.

None of these were decided in this batch.

## 17. Participant-facing release restrictions

Release stays **blocked**. The open conditions are:
- no real OIDC login;
- consent and role semantics not agreed;
- no backup or restore;
- remote CI never observed;
- limits not benchmarked;
- the prod tiler uses a read-write storage key;
- scientific methods not validated (M05);
- the pilot and ethics questions are open.

No deployment, push or publication happened.

## 18. Updated M03–M17 dependency readiness

| Module | Depends on | Readiness |
|---|---|---|
| M03 place exploration & handoff | M01, M02 | **Ready to start engineering**: AOI validation, admission and policy exist. Login handoff needs the OIDC decision; design it against the identity seam |
| M04 discovery & Sensor Passport | M01, M02 | Ready: SSRF guard, provider slots/deadline. Restricted source-asset delivery is still to build |
| M05 comparison & processing | M02, M04 | Engine ready (operation registry, fenced provenance). Science decisions outstanding (§16) |
| M06–M07 | M04/M05 | Not started; policy and inventory patterns apply |
| M08 drafts & consent | M01 | Blocked on consent semantics |
| M09 governance & withdrawal | M01, M08 | Policy roles in place; the withdrawal-ledger-before-serving check (M02) is not built |
| M10–M17 | later modules, evidence of need | Not assessed in this batch |

## 19. Recommended first M03 implementation slice

**M03-S1: canonical AOI from map and non-drag controls.** One validated canonical geometry, whether it comes from map drawing, coordinate entry or place search. Reuse `admission.validate_aoi` on the server and validate the same rules on the client. Distinguish city-scale discovery from small-area analysis with the pixel budget. Cancel requests and suppress stale responses when the AOI changes, and test keyboard and list flows.

It needs no owner decision. Defer the login handoff (M03-S2) until the OIDC provider is chosen, but define its one-time, short-lived handoff contract against the identity seam.

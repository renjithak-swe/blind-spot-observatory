# Blind Spot Observatory (BSO)

A research observatory that keeps satellite evidence, sensing limitations, processing decisions, interpretations and governance in one traceable investigation. It shows what satellites cannot see, and it never treats "not detected" as "absent". It is not a GIS tool, a dashboard or a chatbot.

## Tech stack

| Layer | Technology |
|---|---|
| Web | React 18, TypeScript 5, Vite 6, React Router 7, MapLibre GL 5, Playwright (e2e) |
| API | Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2 (async) + asyncpg, Alembic, Pydantic 2, Shapely, pyproj, pystac-client, PyJWT |
| Worker | Python, rasterio, Postgres-backed job queue (leases), scratch volume |
| Data | PostgreSQL + PostGIS (schema `bso`, 36 migrations), MinIO (S3) for products |
| Tiles | TiTiler (internal network only, no egress) |
| Auth | JWT roles (STEWARD, CONTRIBUTOR); OIDC login via Auth0 (optional) |
| Tooling | uv, Docker Compose, Make, pytest, ruff, mypy |

## Architecture (C4)

Colours: dark blue = the BSO system, mid blue = containers, white = outside the system.

### Level 1: system context

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#ffffff','primaryBorderColor':'#0b2a5b','primaryTextColor':'#0b2a5b','lineColor':'#1d4ed8','fontFamily':'sans-serif'}}}%%
flowchart LR
  classDef person fill:#ffffff,stroke:#0b2a5b,stroke-width:2px,color:#0b2a5b
  classDef sys fill:#0b2a5b,stroke:#0b2a5b,color:#ffffff
  classDef ext fill:#ffffff,stroke:#1d4ed8,stroke-dasharray:4 3,color:#0b2a5b

  guest(["Guest<br/>explores, read-only"]):::person
  contrib(["Contributor<br/>drafts and submits"]):::person
  steward(["Steward<br/>reviews, decides"]):::person
  bso["Blind Spot Observatory<br/>evidence, limitations, claims,<br/>contributions, governance"]:::sys
  stac[("STAC catalogues<br/>Earth Search, CDSE")]:::ext
  idp["Auth0 (OIDC)"]:::ext
  geo["Place search"]:::ext

  guest --> bso
  contrib --> bso
  steward --> bso
  bso -->|discover scenes| stac
  bso -->|sign-in| idp
  bso -->|geocode| geo
```

### Level 2: containers

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#ffffff','primaryBorderColor':'#0b2a5b','primaryTextColor':'#0b2a5b','lineColor':'#1d4ed8','fontFamily':'sans-serif'}}}%%
flowchart TB
  classDef c fill:#1d4ed8,stroke:#0b2a5b,color:#ffffff
  classDef db fill:#0b2a5b,stroke:#0b2a5b,color:#ffffff
  classDef ext fill:#ffffff,stroke:#1d4ed8,stroke-dasharray:4 3,color:#0b2a5b

  user(["Browser user"]):::ext
  subgraph BSO["Blind Spot Observatory (Docker Compose)"]
    web["Web app<br/>React + Vite + MapLibre<br/>:5173"]:::c
    api["API<br/>FastAPI<br/>:8000"]:::c
    worker["Worker<br/>rasterio processing"]:::c
    tiler["TiTiler<br/>internal only, port 80"]:::c
    pg[("PostgreSQL + PostGIS<br/>:5432")]:::db
    s3[("MinIO S3<br/>bso-products<br/>:9000")]:::db
  end
  stac[("STAC catalogues")]:::ext
  idp["Auth0"]:::ext

  user --> web
  web -->|"REST /api/v1"| api
  api --> pg
  api -->|tiles proxy| tiler
  api -->|enqueue jobs| pg
  worker -->|lease jobs| pg
  worker -->|"put/get products"| s3
  tiler --> s3
  api --> stac
  api --> idp
```

### Level 3: API components (low-level design)

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#ffffff','primaryBorderColor':'#0b2a5b','primaryTextColor':'#0b2a5b','lineColor':'#1d4ed8','fontFamily':'sans-serif'}}}%%
flowchart LR
  classDef m fill:#ffffff,stroke:#1d4ed8,stroke-width:2px,color:#0b2a5b
  classDef core fill:#0b2a5b,stroke:#0b2a5b,color:#ffffff

  subgraph API["apps/api/src/bso (modular monolith)"]
    direction LR
    auth["auth<br/>JWT, OIDC, policy"]:::core
    db["db<br/>async session"]:::core
    subgraph Evidence["Evidence and sensing"]
      places:::m
      aoi:::m
      catalogue["catalogue<br/>STAC providers"]:::m
      evidence["evidence<br/>passports, versions"]:::m
      limitations:::m
      blindspots["blindspots<br/>missingness, temporal"]:::m
      capabilities["capabilities<br/>ways of knowing"]:::m
    end
    subgraph Analysis["Processing and reasoning"]
      processing["processing<br/>experiments, jobs"]:::m
      comparison:::m
      provenance:::m
      annotations:::m
      investigations:::m
    end
    subgraph Participation["Participation and governance"]
      contributions:::m
      handoff["handoff<br/>drafts"]:::m
      reviews:::m
      proposals:::m
    end
  end
  auth --> db
  Evidence --> db
  Analysis --> db
  Participation --> db
  domain[("packages/domain<br/>enums and rules")]:::core
  Evidence --> domain
  Analysis --> domain
  Participation --> domain
```

Request path: route (Pydantic-validated input) → central policy check → module service → `async with async_session_factory() as s: async with s.begin()` → SQL with `CAST(:param AS type)`; PostGIS geometry leaves as `ST_AsGeoJSON` and enters via `ST_GeomFromGeoJSON`.

## Database diagram

Simplified: key tables and foreign keys from the migrations (columns omitted; 50+ tables in schema `bso`). Evidence versions are immutable.

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#dbeafe','primaryBorderColor':'#0b2a5b','primaryTextColor':'#0b2a5b','lineColor':'#1d4ed8','fontFamily':'sans-serif'}}}%%
erDiagram
  actor ||--o{ role_grant : has
  actor ||--o{ investigation_membership : joins
  actor ||--o{ handoff_draft : drafts
  investigation ||--o{ investigation_membership : has
  investigation ||--o{ area_of_interest : covers
  investigation ||--o{ investigation_question : asks
  investigation ||--o{ claim : holds
  investigation ||--o{ contribution : receives
  investigation ||--o{ comparison_assessment : runs
  investigation ||--o{ temporal_assessment : runs
  investigation ||--o{ processing_job : queues
  evidence ||--o{ evidence_version : versions
  evidence_version ||--o{ evidence_asset : files
  evidence_version }o--|| catalogue_item_snapshot : from
  evidence_version ||--o{ evidence_limitation_link : limited_by
  limitation ||--o{ evidence_limitation_link : applies_to
  claim ||--o{ claim_evidence_link : supported_by
  evidence_version ||--o{ claim_evidence_link : supports
  claim ||--o{ claim_disagreement_link : challenged_by
  disagreement ||--o{ claim_disagreement_link : on
  comparison_assessment ||--o{ comparison_input : uses
  processing_experiment ||--o{ processing_job : spawns
  processing_job ||--o{ processing_attempt : tries
  processing_job ||--o{ processing_job_input : reads
  processing_attempt ||--o| processing_manifest : records
  processing_manifest ||--o{ derived_product : produces
  evidence_version ||--o{ derived_product : derives
  contribution ||--o{ contribution_revision : revises
  contribution ||--o{ consent_record : consents
  contribution ||--o{ contribution_asset : attaches
  contribution ||--o{ review : reviewed_by
  contribution ||--o{ review_message : dialogue
  contribution ||--o{ withdrawal_request : withdrawn_by
  contribution ||--o{ contribution_relation : relates
  contribution ||--o{ observation_proposal : prompts
  observation_proposal ||--o{ proposal_participant : joined_by
  observation_proposal ||--o{ proposal_comment : discussed_in
```

## Run it

Needs Docker, [uv](https://docs.astral.sh/uv/) and Node 20+.

```bash
# 1. Dev stack: db, migrations, api, worker, storage (from the repo root)
# dev secrets are placeholders in infra/docker-compose.yml; replace them for any real deployment
docker compose -f infra/docker-compose.yml up -d --quiet-pull --build
docker compose -f infra/docker-compose.yml run --rm migrate    # apply Alembic migrations

# 2. Optional internal tile server (profile `tiler`)
make tiler-up

# 3. Web UI at http://localhost:5173
cd apps/web && npm ci && npm run dev

# API: http://localhost:8000  (health: /health; Swagger at /docs in development only)
```

The API only accepts browser writes from the origin named in `PUBLIC_BASE_URL` (default `http://localhost:5173`, the Vite dev server). If you serve the web app on another port, for example `vite preview` on 4173, start the stack with `PUBLIC_BASE_URL=http://localhost:4173` or guest saves and sign-in answer `Origin check failed`.

After API code changes: `docker compose -p infra -f infra/docker-compose.yml up -d --quiet-pull --build api`.

Stop: `make down`. Logs: `docker compose -f infra/docker-compose.yml logs --tail 50 api worker`.

### Tests and checks

```bash
make test-db-up && make test      # API + worker tests, disposable *_test DB only
make migrate-roundtrip            # up / down / up on a clean DB
cd apps/web && npm run typecheck && npm run build
cd apps/web && npx playwright test --workers=2
make ci-local                     # everything CI runs, on a clean clone
```

## More

Project state and next action: `docs/implementation/PROJECT_STATE.md`, `SESSION_HANDOFF.md`. Architecture and decisions: `docs/architecture/`, `docs/implementation/DECISION_LOG.md`. Project rules: `CLAUDE.md`.

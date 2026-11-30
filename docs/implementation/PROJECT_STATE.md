# BSO Project State

Last verified: 2026-11-30  
Architecture version: Consolidated v1.0 (10 review rounds, no code committed)

---

## Repository status

Not a git repository. `git init` awaiting approval.

## Modules completed

None. Zero application code exists.

## Modules in progress

None.

## Modules not started

Listed by implementation dependency order (gates from LLD/Artifact 06):

| Epic | Module | Priority | Prerequisite |
|------|--------|----------|--------------|
| E00 | Repository bootstrap and Docker Compose infrastructure | P0 | None |
| E01 | Domain model, PostgreSQL/PostGIS migrations, core entities | P0 | E00 |
| E02 | STAC provider adapters and evidence discovery | P0 | E01 |
| E03 | Evidence registration and Sensor Passport API | P0 | E02 |
| E04 | Raster processing worker, provenance and manifests | P0 | E03 |
| E05 | Limitation and observability records | P1 | E04 |
| E06 | Claims, disagreement and comparison assessment | P1 | E05 |
| E07 | Spatial investigation UI (React + MapLibre) | P1 | E03 |
| E08 | Integration tests, demo investigation, CI | P0 | E01–E07 |

**Pre-implementation gate (data feasibility):**  
A `data-feasibility/` Python utility (designdoc-04/Artifact 05) should validate that Sentinel-2 and Landsat acquisitions are discoverable over Bellandur Lake before committing to E02 scope. This is independent of the backend language decision and can begin immediately.

## Tests actually executed

None.

## Known bugs and limitations

No code exists yet. Known design risks:

1. STAC provider discovery is unvalidated against live catalogues.
2. Cross-sensor comparison data pair availability is unconfirmed.
3. Raster processing correctness (Sentinel-2 baseline-aware scaling, Landsat DN conversion) requires test fixtures with real data.

## Decisions awaiting approval

| # | Decision | Options | Documents |
|---|----------|---------|-----------|
| ~~D-01~~ | ~~Backend language~~ | **Resolved: Python/FastAPI** | CLAUDE.md updated 2026-11-30 |
| ~~D-02~~ | ~~Job queue broker~~ | **Resolved: PostgreSQL** SELECT FOR UPDATE SKIP LOCKED | CLAUDE.md confirmed 2026-11-30 |
| D-03 | Copernicus STAC endpoint | New endpoint `https://stac.opensearch.dataspace.copernicus.eu/v1` must replace old one before 2027-01-12 | Artifact 05/06 |
| D-04 | Authentication provider | OIDC-compatible; specific provider not chosen | secuitirtydesign.txt |
| D-05 | Data feasibility gate | Run before E01 or in parallel? | designdoc-04, Artifact 05 |
| D-06 | `git init` and remote repository | Needed to begin E00 | — |

**D-01 and D-02 must be resolved before writing a single line of application code.**

## Next recommended task

1. Resolve D-01 (backend language) and D-06 (git init).
2. Run data feasibility utility against live STAC providers (Python, independent of D-01).
3. Implement E00: repository bootstrap, Docker Compose, CI.

## Last verified Git commit

None. Repository is not initialised.

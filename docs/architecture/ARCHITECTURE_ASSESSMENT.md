# BSO Architecture Assessment

Prepared: 2026-11-30  
Based on: 11 research documents (Folder A), 7 architecture documents (Folder B), CLAUDE.md  
Status: **Awaiting approval before implementation begins**

---

## 1. Project understanding

**Challenge statement:**  
An experimental planetary observatory could bring open satellite and environmental data into an interface that reveals the scales, resolutions, assumptions, and uncertainties of different sensing systems, while allowing scientists,
artists, ecologists, and citizens to annotate datasets, identify blind spots, contribute alternative questions, and propose what might be worth observing differently. It also requires practical answers to hard design questions: how to represent absence and uncertainty, how to distinguish scientifi c data from interpretation, situated knowledge, and speculation, how contributions are reviewed, and how such a shared space is governed and sustained over time.

**What BSO is:**  
An investigation and knowledge infrastructure for exploring how environmental and planetary knowledge is produced, challenged and governed. Its distinctive value is connecting satellite observations, sensing limitations, processing decisions, interpretations and governance in one traceable investigation environment for a specific area of interest (Bellandur Lake, Bengaluru, India for M1).

**What BSO is not:**  
Not a satellite data catalogue, GIS application, environmental dashboard, autonomous AI chatbot, or replacement for existing scientific data infrastructures.

**Central design thesis:**  
A catalogue item is not automatically evidence. A raster is not automatically an observation. A comparison is not automatically a conclusion. The platform must preserve these distinctions throughout the data lifecycle.

**Primary user workflow (M1):**  
Create investigation → formulate question → discover evidence from STAC providers → inspect Sensor Passport → assess comparability → process (NDVI or water index) → inspect output with provenance → compare observations → record disagreements and limitations → contribute situated knowledge → create competing claims → propose alternative observations.

---

## 2. Requirements traceability

| Fellowship/LAS challenge requirement | BSO capability | Domain responsibility | M1 deliverable |
|---|---|---|---|
| Connect evidence to its production conditions | Sensor Passport and ObservationRecord | Evidence module | Sentinel-2 acquisition metadata with instrument characteristics |
| Make observation limitations visible | Limitation model (3 dimensions: availability, detection, interpretation) | Scientific Assessment | Cloud/shadow fraction, temporal gaps, resolution constraints |
| Support competing interpretations | Epistemic classes, Claim and Disagreement models | Knowledge module | Two competing claims linked to evidence with SUPPORTS/CHALLENGES |
| Govern contributed knowledge | Contribution, ConsentRecord, AccessPolicy, withdrawal workflow | Governance module | Minimal safe contribution with consent tracking |
| Trace conclusions to evidence | Processing manifests, provenance graph | Provenance / Processing | Reproducible NDVI derivation with exact input fingerprints |
| Compare observations responsibly | Purpose-first compatibility assessment, not simple subtraction | Scientific Assessment | ComparisonAssessment before computation |
| Propose alternative observations | ObservationProposal from limitation or disagreement | Knowledge module | At least one proposal linked to a documented limitation |

**What the fellowship challenge does not require and BSO must not build:**  
Universal confidence scores, popularity-based scientific validation, automatic ecological truth determination, AI as an authorization path, or a replacement for existing catalogue infrastructure.

---

## 3. Consolidated architecture (agreed decisions)

### 3.1 Structural pattern

Modular monolith for the application layer. Separate Python processing worker for raster execution. Docker Compose for M1 deployment. Single server for accessible demonstrator.

### 3.2 Application modules and ownership

| Module | Responsibility | Canonical store |
|---|---|---|
| Investigation | Research context, questions, AOI, scope | `bso.investigation`, `bso.area_of_interest` |
| Catalogue | STAC provider adapters, discovery, snapshot retention | `bso.catalogue_item_snapshot`, `bso.external_source` |
| Evidence | Evidence identity, versions, assets, integrity | `bso.evidence`, `bso.evidence_version`, `bso.evidence_asset` |
| Processing | Experiments, jobs, attempts, manifests | `bso.processing_experiment`, `bso.processing_job`, `bso.processing_attempt`, `bso.processing_manifest` |
| Scientific Assessment | Compatibility, comparison, disagreement, limitations | `bso.comparison_assessment`, `bso.disagreement`, `bso.limitation` |
| Knowledge | Claims, interpretations, proposals | `bso.claim`, `bso.observation_proposal` |
| Governance | Contributions, consent, rights, access policy | `bso.contribution`, `bso.consent_record`, `bso.access_policy` |
| Export | Publication and export records | `bso.export_record` |

Modules communicate through application interfaces. No module mutates another module's tables directly.

### 3.3 Database

PostgreSQL/PostGIS is the system of record for all domain entities.  
Single `bso` schema for M1 (database design document uses `bso.*`; LLD proposed separate schemas per module — the simpler approach is correct for M1).  
Enums for stable domain states (review states, epistemic classes, job states).  
Reference tables for evolving vocabularies.  
Object storage for raster assets, large derived products and processing manifests.

**Key domain invariants (non-negotiable):**
1. `evidence.id` is the stable BSO identity — not the STAC Item ID.
2. `evidence_version` is immutable after creation; new content = new version.
3. `processing_experiment` is immutable; parameter change = new experiment linked to previous.
4. Processing job publication: staged key → validate → immutable final key → PostgreSQL transaction.
5. Governance restrictions propagate to all derived products, tiles, caches and exports.
6. Epistemic classification and review status are independent columns.
7. Unknown values must remain unknown, not represented as zero.

### 3.4 Processing architecture

Experiment (immutable scientific definition) → Job (execution request) → Attempt (single worker execution).  
Fencing tokens (lease_generation) prevent stale worker publication.  
Idempotency: processing fingerprint = hash(exact inputs + operation + params + AOI + environment).  
Retry policy: transient infrastructure failures get automatic retry; scientific/input failures do not.  
Exponential backoff: `delay_n = min(delay_max, base × 2^(n-1)) + jitter`.

### 3.5 Scientific comparison principles

Comparison starts with a declared research purpose, not raster subtraction.  
ComparisonAssessment records compatibility across six dimensions (Temporal, Spatial, Spectral, Processing, Quality, Measurement support) before execution.  
Three disagreement classes: SENSOR_DISAGREEMENT, PROCESSING_DISAGREEMENT, EVIDENCE_INTERPRETATION_DISAGREEMENT.  
Correlation is not agreement. IoU is not accuracy. Never present conditional comparison as authoritative.

### 3.6 Governance

Contribution lifecycle: DRAFT → SUBMITTED → UNDER_REVIEW → ACCEPTED/REJECTED/NEEDS_REVISION → RESTRICTED/WITHDRAWAL_REQUESTED → UNDER_STEWARDSHIP_REVIEW → WITHDRAWN/PARTIALLY_WITHDRAWN.  
Consent is versioned; never overwrite — create new ConsentRecord version.  
Withdrawal is a dependency-aware workflow, not a database deletion.  
AI is excluded from restricted contributions in M1.

### 3.7 Frontend (agreed)

React + TypeScript + Vite.  
MapLibre GL JS + deck.gl for geospatial layers.  
TiTiler for COG raster tile serving.  
Key views: Investigation Workspace, Sensor Passport, Comparison Explorer, Provenance Explorer.  
Avoid a map-only interface — uncertainty, epistemic status and scientific reasoning must be surfaceable.

### 3.8 Data sources for M1

| Provider | Catalogue endpoint | Collection |
|---|---|---|
| Copernicus | `https://stac.opensearch.dataspace.copernicus.eu/v1` (**new endpoint**) | `sentinel-2-l2a` |
| USGS | `https://landsatlook.usgs.gov/stac-server/` | `landsat-c2l2-sr` |
| NASA/Planetary Computer | `https://planetarycomputer.microsoft.com/api/stac/v1/` | `hls2-s30`, `hls2-l30` |

**Urgent:** The old Copernicus endpoint (`https://stac.dataspace.copernicus.eu/v1`) is decommissioned on **2027-01-12** (43 days). Build against the new endpoint from day one.

### 3.9 Security model (agreed)

OIDC authentication. RBAC/ABAC resource-level authorization enforced server-side. Frontend visibility is not access control.  
Worker isolation with resource limits. SSRF protection for remote asset fetching.  
Credentials out of source code, prompts and logs.  
Governance restrictions propagate to derived products, tiles, caches and AI retrieval.

---

## 4. Architecture gaps and open questions

### 4.1 CRITICAL: Backend language (Decision D-01)

**Conflict:**

| Source | Decision |
|---|---|
| `CLAUDE.md` (project instructions) | Java / Spring Boot |
| `research/architecture/collateddesign.txt` (consolidated baseline v1.0) | Java / Spring Boot |
| `research/architecture/apidesign.txt` (API LLD) | Java / Spring Boot |
| `research/Fellowship-reviewer-outputs/designdoc-01` through `designdoc-09` (review conversations) | Python / FastAPI |
| `research/Fellowship-reviewer-outputs/05.md.txt` (Artifact 05 — Implementation Blueprint) | Python / FastAPI / uv |
| `research/Fellowship-reviewer-outputs/06.txt` (Artifact 06 — Engineering Backlog) | Python / FastAPI / uv |

**Analysis:**  
The consolidated Folder B documents (architecture baseline) aligned on Java/Spring Boot. The most recent implementation artifacts (05/06, the actionable blueprints) returned to Python/FastAPI. CLAUDE.md was written against the Spring Boot decision and reflects that.

**Consequences of each choice:**

**Java/Spring Boot:**
- Flyway for migrations. Spring Data JDBC or JPA for domain model. Spring Security for OIDC/RBAC.
- Separate Python worker communicates with API via versioned PostgreSQL job contract — no shared code possible.
- More verbose but robust type system. Well-understood Spring Boot testing model.
- Requires maintaining a contract boundary between Java API and Python worker at the manifest/job level.

**Python/FastAPI:**
- Alembic for migrations. SQLAlchemy for domain model. python-jose or similar for OIDC.
- API and worker share Python domain models, reducing duplication.
- Rasterio, pystac, GDAL, numpy/xarray are Python-native — no FFI overhead.
- uv provides fast, reproducible dependency management.
- More natural for a small team with strong Python geospatial expertise.

**Recommendation (for discussion only — user must decide):**  
Python/FastAPI eliminates the cross-language contract complexity and shares models with the processing worker. The consolidated Spring Boot decision in Folder B appears to have been reconsidered in Artifacts 05/06. However, CLAUDE.md is the active instruction and must be respected until the user explicitly changes it.

**This decision must be made before writing any application code.**

### 4.2 CRITICAL: Job queue broker (Decision D-02)

**Conflict:**

| Source | Decision |
|---|---|
| Most design docs (designdoc-05, collateddesign, designdoc-09) | PostgreSQL SELECT FOR UPDATE SKIP LOCKED |
| Artifact 06 engineering backlog | Redis (with broker-style worker-to-broker connection) |

**Analysis:**  
The PostgreSQL queue eliminates a Redis dependency and is sufficient for M1 workloads. Redis/Celery adds operational complexity but is a more conventional async task pattern. The PostgreSQL approach has the stronger design pedigree in the research documents.

**Recommendation:** PostgreSQL-backed queue for M1. CLAUDE.md does not mention Redis. Add Redis only when PostgreSQL queue proves insufficient.

### 4.3 Database schema organization

The LLD proposed 8 separate PostgreSQL schemas (core, evidence, processing, analysis, knowledge, contribution, governance, provenance). The database design document uses a single `bso` schema with prefixed table names. The single schema is simpler for M1; module-level schemas can be added later.

**Recommendation:** Single `bso` schema for M1. Record this as ADR-DB-01.

### 4.4 Authentication provider

No OIDC provider is specified. For M1 with limited reviewers, options include Keycloak (self-hosted), Auth0 (managed) or a simple JWT implementation. This decision affects the Docker Compose setup.

### 4.5 Data feasibility unvalidated

The designated study area (Bellandur Lake, Bengaluru) and all three STAC providers are unvalidated. No live queries have been run. The feasibility utility in `designdoc-04`/Artifact 05 has not been implemented or executed. Cross-sensor comparison pair availability (Sentinel-2 ↔ Landsat close in time) is unconfirmed.

**This is a risk gate.** If no suitable acquisition pairs exist, the comparison module scope changes.

### 4.6 Git repository not initialised

The working directory is not a git repository. Branching strategy, CI pipeline target and remote hosting are undecided.

---

## 5. Technology assessment

| Component | Decision status | Assessment |
|---|---|---|
| PostgreSQL/PostGIS | Decided | Correct. Authoritative domain store with spatial support. |
| React + TypeScript + Vite | Decided | Correct. Modern frontend stack. |
| MapLibre GL JS | Decided | Correct. Open-source, permissive licence. |
| TiTiler | Decided | Correct. COG-native raster tile server. |
| PySTAC Client | Decided | Correct. Standard STAC discovery library. |
| Docker Compose | Decided (M1) | Correct for laptop and single-server deployment. |
| **Backend (Java/Spring Boot vs Python/FastAPI)** | **OPEN — D-01** | **Must be resolved before E00.** |
| **Job queue (PostgreSQL vs Redis)** | **OPEN — D-02** | **Recommend PostgreSQL; must confirm.** |
| Kafka | Explicitly excluded | Correct — not needed for M1 scale. |
| Kubernetes | Explicitly excluded | Correct — Docker Compose sufficient for M1. |
| Neo4j | Explicitly excluded | Correct — PostgreSQL handles provenance graph. |
| Celery | Implicitly excluded by PG queue decision | Revisit only if D-02 chooses Redis. |
| Object storage | Decided (S3-compatible) | MinIO for local dev; durable object storage for hosted demo. |
| OIDC provider | Undecided — D-04 | Must choose before implementing auth. |

---

## 6. Implementation roadmap

### Pre-implementation (immediate, unblocked)

- **[NOW]** Resolve D-01 (backend language) — required before any application code.
- **[NOW]** Resolve D-06 (git init) — required before any code is committed.
- **[Parallel]** Run data feasibility utility — Python, independent of D-01, validates STAC access and acquisition availability before E02 scope is locked.

### M1 implementation sequence

**E00 — Repository and infrastructure** (gate: nothing else can start)
- Monorepo structure (`apps/api`, `apps/web`, `contracts`, `infra`, `data`, `scripts`, `docs`)
- Docker Compose: PostgreSQL/PostGIS, object storage (MinIO), TiTiler
- Database migration runner (Flyway if Java; Alembic if Python)
- CI: lint, type check, unit tests, integration tests against real database
- Health endpoints

**E01 — Domain model and migrations** (gate: agreed database schema required)
- Core tables: investigation, area_of_interest, evidence, evidence_version, evidence_asset
- Processing tables: processing_experiment, processing_job, processing_attempt, processing_manifest
- Assessment tables: comparison_assessment, disagreement, limitation
- Knowledge tables: claim, claim_evidence, observation_proposal
- Governance tables: contribution, consent_record, access_policy
- All with appropriate constraints, enums and indices

**E02 — STAC provider adapters and discovery**
- Provider adapter abstraction (Copernicus new endpoint, USGS, Planetary Computer)
- Catalogue item snapshot retention
- Discovery → candidate → registration workflow
- Evidence identity separated from STAC Item identity

**E03 — Evidence registration and Sensor Passport**
- Evidence registration API
- EvidenceVersion and EvidenceAsset creation
- Sensor Passport view (instrument characteristics, acquisition context, limitations)

**E04 — Raster processing worker and provenance**
- Processing experiment creation and immutability
- Job queue (PostgreSQL-backed)
- Worker: Sentinel-2 baseline-aware scaling, NDVI computation, COG output
- Processing manifest with exact input fingerprints
- Staged publication with checksum verification

**E05 — Limitations and observability**
- Limitation records (availability, detection, interpretation dimensions)
- Cloud/shadow/nodata fraction calculation
- Temporal gap identification

**E06 — Claims, disagreement and comparison**
- ComparisonAssessment with six compatibility dimensions
- Disagreement records with three-class taxonomy
- Claim and Interpretation with SUPPORTS/CHALLENGES/QUALIFIES evidence links

**E07 — Investigation UI**
- Investigation Workspace (not a map-first interface)
- Sensor Passport view
- Comparison Explorer
- Provenance Explorer (evidence lineage)
- Contribution and proposal forms (minimal safe version)

**E08 — Integration, demo and CI**
- End-to-end test: create investigation → discover → register → process → compare → interpret
- Demo investigation for Bellandur Lake (pre-loaded or reproducible)
- All 10 domain invariant tests from LLD

### M1.1 (after M1)

Contribution governance, consent UI, stewardship workflow, situated knowledge with richer review.

### M2 (later)

Cross-sensor comparison (Sentinel-2 ↔ Landsat), uncertainty fields, federated catalogue search, richer proposal workflow.

---

## 7. Architecture decision records

### ADR-00: Modular monolith for M1

**Decision:** One deployable application process (the API server), one separately executable Python processing worker. No microservices.  
**Rationale:** Complexity of distributed systems is unwarranted at M1 scale and team size. Module contracts are enforced through application interfaces, not network boundaries.  
**Consequence:** A later split to separate services requires extracting module interfaces that should already be explicit.

---

### ADR-01: PostgreSQL/PostGIS as authoritative domain store

**Decision:** All domain entities reside in PostgreSQL. Object storage holds raster assets and manifests. No other authoritative store.  
**Rationale:** PostgreSQL provides spatial types, strong consistency, ACID transactions and row-level locking needed for the job queue.  
**Consequence:** No Neo4j, Cassandra or document store for domain data.

---

### ADR-02: Evidence has an independent identity and lifecycle

**Decision:** `evidence.id` is the BSO primary key. STAC Item IDs are stored in `catalogue_item_snapshot`. No STAC Item ID is a BSO primary key.  
**Rationale:** The same satellite acquisition may be relevant to multiple investigations. Evidence identity must survive provider re-cataloguing.  
**Consequence:** Registration always creates or matches a BSO Evidence record first; STAC metadata is stored as a snapshot, not the domain record.

---

### ADR-03: Processing experiment immutability

**Decision:** A ProcessingExperiment is immutable after creation. Any parameter change creates a new experiment linked to the previous one via `parent_experiment_id`.  
**Rationale:** Scientific reproducibility requires that an experiment definition cannot be retroactively changed. The lineage of parameter variations must be traceable.  
**Consequence:** Users cannot edit experiments; they create variations. The UI must make this understandable.

---

### ADR-04: Job queue in PostgreSQL for M1

**Status:** PROPOSED — pending resolution of D-02.  
**Decision:** Processing jobs are managed via PostgreSQL tables with SELECT FOR UPDATE SKIP LOCKED. No Redis or Celery for M1.  
**Rationale:** Eliminates a Redis operational dependency. PostgreSQL queue is sufficient for the M1 workload (a small number of concurrent raster jobs).  
**Consequence:** If D-02 chooses Redis, this ADR is superseded.

---

### ADR-05: Epistemic classification is independent of review status

**Decision:** `epistemic_character` (EMPIRICAL / INFERRED / SITUATED / SPECULATIVE) and `review_status` (NOT_REVIEWED / UNDER_REVIEW / REVIEWED / DISPUTED / WITHDRAWN) are separate columns on every relevant entity.  
**Rationale:** A REVIEWED claim may still be SPECULATIVE. An EMPIRICAL observation may be DISPUTED. Conflating the two would obscure the nature of scientific evidence.  
**Consequence:** UI must present both dimensions; no single truth score.

---

### ADR-06: Comparison is purpose-driven, not raster subtraction

**Decision:** A ComparisonAssessment recording the research purpose and six compatibility dimensions is required before any comparison computation is executed.  
**Rationale:** Direct raster subtraction implies comparability that may not exist. Processing choices, spatial support and spectral characteristics must be assessed first.  
**Consequence:** The comparison API has an explicit two-step workflow: assess → (approved) → execute.

---

### ADR-07: Governance restrictions propagate

**Decision:** Any access restriction on a Contribution propagates to all derived products, tiles, caches, indices, embeddings and exports that depend on it.  
**Rationale:** A contribution that is later restricted or withdrawn must not remain visible through its derivatives.  
**Consequence:** Withdrawal is a dependency graph traversal, not a simple row deletion. The governance module must maintain a `governance_impact` lineage table.

---

### ADR-08: AI is assistive, not authoritative

**Decision:** AI may assist with question formulation and candidate surfacing. AI may not approve claims, reviews, publications or access decisions.  
**Rationale:** AI as an authorization mechanism would undermine scientific integrity and governance.  
**Consequence:** All AI interactions are logged and auditable. Restricted contributions are excluded from AI retrieval in M1.

---

### ADR-09: STAC is external discovery only

**Decision:** BSO uses STAC only for external discovery and catalogue snapshot retention. BSO does not become a STAC provider in M1.  
**Rationale:** BSO's value is the investigation and evidence relationship layer, not catalogue management.  
**Consequence:** Provider endpoint URLs are configuration, not hardcoded. The Copernicus endpoint change (old → new, 2027-01-12) is a configuration update, not a code change.

---

### ADR-10 (OPEN): Backend language

**Status:** Unresolved. See §4.1.  
**Options:** (A) Java/Spring Boot (CLAUDE.md, Folder B baseline). (B) Python/FastAPI (design conversations, Artifact 05/06).  
**Must be resolved before E00.**

---

## 8. What is complete

| Level | Status |
|---|---|
| Research completed | Yes — 11 Folder A documents, 7 Folder B documents read |
| Architecture designed | In research conversations — 10 review rounds |
| Architecture consolidated | Yes — Folder B consolidation documents |
| Code implemented | **None** |
| Tests executed | **None** |
| External integrations validated | **None** (STAC providers unqueried) |
| Data feasibility confirmed | **No** |
| Git repository initialised | **No** |

---

*Next action: resolve D-01 (backend language) and D-06 (git init), then proceed to E00.*

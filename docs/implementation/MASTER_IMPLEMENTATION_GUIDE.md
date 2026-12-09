# BSO master implementation guide

Digest of the owner's master prompt (verbatim: [MASTER_PROMPT_ORIGINAL.md](MASTER_PROMPT_ORIGINAL.md), cited as MP§n), reconciled with the repository on 2026-12-08 ([MASTER_PROMPT_RECONCILIATION.md](MASTER_PROMPT_RECONCILIATION.md)). Read only the section for the task at hand; `architecture_index.md` maps tasks to sections. On conflict, the order is: owner's latest instruction > this guide > MP verbatim > older docs. Record every conflict in DECISION_LOG.

> History: the first version (2026-12-08) was assembled from ROADMAP/DoD/ARCHITECTURE because the prompt was unavailable (D-M00-2). It was replaced by this reconciled digest once the prompt arrived (Q-01 closed).

## G1. Purpose (MP§1)
- BSO shows how satellites, sensors, methods, models, ecological surveys, artistic inquiry and lived experience make things visible or overlooked.
- People explore a place, understand sensing limits, compare where valid, find blind spots, contribute knowledge, ask open questions, propose other ways of observing, keep disagreement and uncertainty, govern shared knowledge and withdraw consent.
- It is **not** a GIS dashboard, satellite catalogue, monitoring dashboard or AI chatbot. Every technical decision serves a product or research need.

## G2. Sources and authority (MP§2)
- **Target:** the latest approved architecture + DoD.
  - **Approved:** none of ADRs A01–A18 is approved yet; all are "Proposed" (Q-13). Treat them as the target baseline. Any divergence needs a new ADR.
- **What is implemented:** the repository.
- **Product references:** original mockups (`docs/product/original-mockups/`) and `BSO_Fellowship_Interactive.html`.
- Prototype data is illustrative, never findings.
- Conflicts: identify, explain the implications, propose a resolution. Never silently resolve a material architectural conflict.

## G3. Skills (MP§3)
- Check that a skill is installed before relying on it. Installed: graphify, ponytail, security-review, playwright-cli, impeccable, emil-design-eng, shadcn, frontend-design, dataviz, 100x (its CLI is absent).
- Not installed: Taste, artifact-design (Q-04).
- Skills never override invariants, product requirements, privacy or approved decisions.
- Avoid needless subagents and rescans.

## G4. Capability classification (MP§4)
Use exactly these classes in inventories:
- implemented & verified
- implemented, not verified
- partial
- inconsistent with target architecture
- missing
- blocked (external dependency)
- requires scientific validation
- requires collaborative/governance decision

A capability may carry one status class plus the last two as flags. M00 inventory mapping: "unsafe" → inconsistent with target.

## G5. Architecture principles (MP§5)
- **Keep the modular monolith.** Foundation:
  - React/TS + MapLibre
  - FastAPI
  - PostgreSQL/PostGIS + Alembic
  - PG-backed queue
  - isolated raster worker
  - **controlled internal** TiTiler
  - S3-compatible storage
  - STAC adapters
  - optional AI
  - Docker deployment
- **No popularity-driven infrastructure:** no K8s, microservices, Kafka, Redis, Neo4j, vector DBs or agent frameworks without evidence.
- **An architecture change needs an ADR** stating the problem, constraints, alternatives, trade-offs, security and ops implications, migration, evidence, and revisit conditions.

## G6. Module order (MP§6, ROADMAP, owner sequence 2026-12-08)
- Module scope: ROADMAP table + DoD. Current slice sequence: PROJECT_STATE §Slice plan.
- Kept from the ROADMAP handoff: produce an **ADR + threat model** for identity/disclosure, queue and tile egress during M01/M02. After M01/M02, build **one vertical slice M03→M07** with real bounded evidence before M08/M09/M11, and the rest only after validation.
- M15 (AI) is optional and never blocks manual participation.
- M17 is conditional on demonstrated need.
- Do not implement all P2.

## G7. Scientific requirements (MP§7). Also invariants in CLAUDE.md
- **Never conflate:**
  - non-detection / absence
  - unknown / zero
  - missing / unchanged
  - nominal grid spacing / effective resolution
  - scene cloud cover / AOI usable coverage
  - correlation / causation
  - processing success / suitability
  - data / interpretation
  - review status / epistemic class
- **Quantitative products** state their inputs, method, calibration, grid, masks, scope and limitations.
- **Comparison:** server-side, purpose-specific compatibility gate. No numeric operations across incompatible observables (e.g. S1 backscatter − S2 NDVI). Visual comparison is allowed with separate legends. Evaluate existing harmonised products before building custom harmonisation (A17).
- **Calibration:** asset-specific metadata and transformation history; no fixed S2 offset assumption; prevent double correction; block unknown calibration for quantitative use (defect H5).
- **Blind spots:** keep five assessment kinds separate:
  1. spatial/quality
  2. temporal availability
  3. capability/detectability
  4. question-specific gaps
  5. human-contributed limitations
- **Missingness classes:** six mutually exclusive classes (ARCHITECTURE §5.4); nearest-neighbour for SCL; area-weighted denominators that close within tolerance.
- No manufactured confidence percentages. Never claim the system finds all blind spots.

## G8. AI (MP§8; A12; M15)
- **Deterministic first:** the capability registry, question requirements, rules and authorised retrieval must work without an LLM.
- **AI may:** explain limitations, structure observations, suggest questions, evidence, methods and relations for human review.
- **AI never:** establishes truth, invents data, resolves disagreements, ranks credibility, reviews or publishes, overrides authorization, infers consent, or executes contributor code.
- **Each request** has an explicit purpose, an authorised retrieval snapshot and consent.
- **Validation:** IDs, versions, field references and numbers. Citation ≠ correctness. Use templates for quantities. Retrieved content is untrusted. Keep original accounts separate from AI output.
- Every workflow works with AI off.

## G9. Security, privacy, governance (MP§9; A09, A10, A18)
- **Authorization:**
  - deny by default
  - keep identity, profiles, permissions, review assignments, consent, publication state and epistemic class distinct
  - professional identity ≠ authority
  - protect direct reads and writes, graph edges, search, counts, exports, tiles, assets and historical publications
- **Spatial privacy:** restricted geometry must not leak via URLs, bbox counts, tiles, heatmaps, search, graph adjacency, exports, media metadata, or logs/analytics. Public spatial queries use only eligible public projections. Use the disclosure registry where justified.
- **Withdrawal:** narrowing, expiry or withdrawal blocks disclosure **immediately** (logical deny). Async cleanup is not enough. Propagate to stories, graph, search, assets and caches. Keep only permitted audit data. No promise to recall downloaded material.
- **Raster:** never public unrestricted TiTiler `url=`. Use opaque authorised asset IDs, staging, internal tiles, network isolation, restricted egress, and CPU/memory limits. Admit geometry and compute before upstream access.
- **Governance:** build the mechanisms (review, clarification, disagreement, appeal, withdrawal). Never invent policies, reviewer appointments, approvals or ethics clearance; record them as collaborative release gates.
- **Release restriction (owner, 2026-12-08):** no public deployment while any of these remain:
  - known critical authorization defects
  - critical application security defects (e.g. C5 stored XSS)
  - unrestricted TiTiler
  - applicable critical dependency vulnerabilities
  
  No real participant data until the consent, authorization and governance gates pass.

## G10. Product and UI (MP§10; PRODUCT_COMPONENTS, traceability CSVs)
- **Preserve:**
  - the Living Atlas design: forest green / warm ivory, editorial type, map-first
  - Observation Ribbon, Sensor Passport, Key Insights, Many Eyes Lens, Missing Map, Many Ways of Knowing
  - five participant experiences
  - Alternative Observation Studio, Knowledge Constellation, Review & Governance, Living Investigation, Unanswered Atlas
- **No generic admin dashboard; not 17 apps.** Use shared workspaces, state and domain components.
- **Trace each component:** intention → component ID → API op → domain service → data source → storage → authz → failure state → acceptance test.
- **Deferred features stay in the design**, shown honestly as unavailable. No fake live data or placeholder calculations.
- **States:** loading, empty, unavailable, partial, error.
- **Accessibility:** keyboard and non-visual equivalents for map, graph and spatial selection.
- **Visual check:** verify against the original references.

## G11. Execution protocol per module/slice (MP§11)
- **A. Inspect:** PROJECT_STATE → SESSION_HANDOFF → index, then only the mapped ARCHITECTURE/API/DoD/test sections and code (graphify first). Find what to reuse.
- **B. Plan:** objective, existing capabilities, gaps, changes, files, API/schema changes, migration and compatibility, security/science risks, test plan, DoD items, dependencies and open decisions. **Owner approval before code.**
- **C. Implement:** smallest complete change, vertical slices, additive migration-safe schema; keep transport, domain, persistence and adapters separate. No unrelated refactors.
- **D. Verify:** unit, integration, migration, API contract, golden scientific fixtures, authz/adversarial, worker concurrency, web typecheck/build, browser + a11y, as applicable. Record real commands and exit codes.
- **E. Review:**
  - Does it meet the user need? Is the science defensible?
  - Authz bypass? Indirect leaks?
  - Provider down? Processing fails? Reproducible?
  - Unneeded complexity? UI matches the product?
  - Works without AI? DoD met?
  - An independent judge (different model) for safety-relevant slices.
- **F. Document:**
  - always: PROJECT_STATE, SESSION_HANDOFF (overwrite), DECISION_LOG (append)
  - when changed: architecture_index, ADRs, API_CONTRACTS
  - known limitations, release conditions

## G12. DoD enforcement (MP§12)
- DoD is the contract. An endpoint or screen existing ≠ done.
- Record six dimensions per module: engineering, scientific validation, security verification, participant validation, governance approval, participant-facing release (eligible/blocked). An agent cannot complete human validation or policy decisions.
- Use synthetic or licensed public data until the release gates pass.

## G13. Engineering quality (MP§13)
- Follow SOLID/DRY/KISS/YAGNI where they help.
- Strong typing, consistent errors, contract-driven work, secure defaults, transactions, idempotency, observable failures.
- Respect repo conventions (CLAUDE.md §Conventions). No pattern for show; explain every new dependency.
- No hard-coded credentials, swallowed exceptions or bypassed tests.
- **Never push, publish or change visibility without explicit authorization.**

## G14. Context efficiency (MP§14)
- Index-first, selective reads, graphify.
- Never load base64-heavy HTML (`*.html` dossiers) when the Markdown/CSV covers it.
- Re-validate old findings against the current revision.
- Bounded logs; compact handoff per slice.

## G15. Delivery (MP§15)
- Implement everything that can responsibly be built now.
- Never fabricate work that depends on participants, reviewers, legal, credentials or governance.
- Use fixtures and configurable policies; keep collaborative gates visible.
- Prefer one defensible end-to-end investigation over many disconnected features.

## G16. Verification commands
| Layer | Command | Where |
|---|---|---|
| Test DB | `make test-db-up` (disposable, migrates to head) / `make test-db-down` | repo root |
| API + worker | `make test` (only against a `*_test` DB; guard exits 4 otherwise) | repo root |
| Web | `npm run typecheck`, `npm run build` | `apps/web/` |
| Migrations | `DATABASE_URL="$BSO_TEST_DATABASE_URL" PYTHONPATH=src uv run --frozen alembic upgrade head` (never against dev without a backup) | `apps/api/` |
| Lint / types | `uv run --frozen ruff check …`; `PYTHONPATH=apps/api/src:worker/src uv run --frozen mypy …` (pre-existing debt, H3) | repo root |

Tests write and delete rows: never point `BSO_TEST_DATABASE_URL` at data you want to keep.

## G17. Mandatory vertical-slice product delivery (owner decision D-VS-1, 2026-12-09; all remaining modules)
Applies to every slice that introduces or changes a user-facing feature, in M03–M17. Backend-only slices remain allowed for infrastructure, migrations, security internals and worker mechanisms that add no user-facing feature. G10–G12 still apply; this adds to them.

**Workflow, per user-facing feature:**
1. Inspect the original approved screen: `docs/product/original-mockups/`, `BSO_Fellowship_Interactive.html`, `PRODUCT_COMPONENTS.md`, both traceability CSVs, screen API contracts.
2. List its components and expected interactions.
3–5. Identify the database entities, domain services and API contracts it needs.
6. Reuse existing code where it fits.
7. Implement the missing backend.
8. Implement the UI.
9. Connect it to the real APIs. No mock data in the app.
10. Handle loading, empty, error, unavailable and unauthorized states.
11. Verify the scientific and security requirements.
12. Test the integrated journey in a real browser (Playwright): desktop and mobile, keyboard, a11y, real API responses, failure states.
13. Compare the rendered screen with the approved mockup (screenshots inspected).
14. Update `COMPONENT_TRACEABILITY.csv` (implementation columns).
15. Commit the verified slice.
16. Continue with the next dependency-ready slice.

**Rules:**
- Do not build several user-facing backend modules and postpone their UI.
- An API, passing backend tests or an unmounted component is not a feature.
- Do not reinterpret the product as a generic dashboard. Keep the Living Atlas identity and every intended feature. Show what is unavailable as unavailable.
- Do not delete a test because new behaviour contradicts it. Decide whether the behaviour legitimately changed, then update it and keep regression coverage.
- Deterministic fixtures for regression tests; real-data journeys verified separately.

**Implementation status vocabulary** (traceability `impl_status`): Fully integrated and verified · Integrated but unverified · UI implemented, API missing · API implemented, UI missing · Component exists but is not mounted · Partially implemented · Not implemented · Blocked by a documented external dependency.

**Completion is tracked in five separate dimensions** per module: engineering infrastructure · backend · frontend · integrated product · release readiness (plus G12's validation and governance dimensions).

## G18. Product design and navigation fidelity (owner decision D-B-1, 2026-12-09; all remaining modules)
The original mockups (`docs/product/original-mockups/`), `BSO_Fellowship_Interactive.html`, `PRODUCT_COMPONENTS.md`, both traceability CSVs and `SCREEN_NAVIGATION_CONTRACT.md` are product implementation contracts, not visual inspiration. Functionality that exists somewhere in the app is not the intended experience.

**Before a user-facing slice:** (1) open and look at the original mockup image; (2) inspect its interactions in the interactive prototype; (3) state its place in the user journey; (4) inventory its components and controls; (5) its entry and exit navigation; (6) required backend capabilities; (7) reuse existing implementation; (8) implement the whole integrated slice; (9) inspect the rendered app; (10) compare with the original; (11) verify navigation and interactions; (12) update traceability and keep screenshots.

**Not screen completion:** an isolated component; part of a screen mounted in an unrelated tab; an API alone; a simplified substitute; tests that skip the intended journey; merging distinct product experiences without a documented, approved reason. Shared components, layouts and services are encouraged; shared code must not erase distinct experiences.

**Preserve:** forest green, warm ivory, sage, ochre, clay; editorial type; cartographic observatory identity; original hierarchy, compositions, whitespace, map contexts, progressive disclosure, multidisciplinary perspectives, intended interactions. No generic dashboards or admin panels.

**Deviations:** do not copy scientifically unsupported figures (invented confidence %, illustrative rings, fake counts) or insecure controls. Keep the component's purpose with defensible information and record the deviation (DECISION_LOG + traceability). Never silently drop a control.

**Acceptance gate:** desktop and phone render inspected against the original; every control and navigation destination exercised; guest and signed-in; real API; permission/unavailable states; keyboard alternatives; justified deviations recorded; before/after screenshots kept (no real participant data). Baselines come from the original design, never from the current implementation. A screen is "fully integrated and verified" only when components, interactions, navigation and backend are all verified. Each module ends with an independent product review.

**Imagery and asset policy (owner standing decision D-B-4, 2026-12-09):** screens are not image-free; imagery is part of the Living Atlas design. Source licence-cleared assets without per-image approval, in this order: USGS Landsat public domain; NASA Earth Observatory / Visible Earth (per-asset rights and NASA guidelines); Wikimedia Commons CC0 / CC BY 4.0 / confirmed PD; project-owned; original BSO illustrations; other sources (e.g. Unsplash) only after the individual licence is verified to allow website use and open-source redistribution. Verify each asset individually. Avoid NC/ND, watermarked, unknown-provenance, paid, and identifiable-person/trademark/endorsement problems; people in editorial photos are never implied to be BSO participants. Never use screenshots of the AI mockups as assets. Record every bundled image in `docs/product/ASSET_PROVENANCE.md` (+ machine manifest): filename, screen/component, purpose, source URL, creator, licence + URL, access date, asset id, modifications, attribution, redistribution assessment, SHA-256; image licences are separate from the code licence; provide an accessible image-credits view. Store locally (no hotlinking), responsive WebP/AVIF, explicit dimensions, lazy loading, performant hero; no image service; keep the thumbnail security policy; add provenance + required-file checks to the verification workflow. Editorial photography, conceptual illustration and scientific evidence stay distinct: stock/illustrative images are never shown as live observations of the AOI or as Missing Map, ecological or participant evidence. Fallback when no cleared photo exists: an original accessible cartographic/editorial illustration in the same component layout.

## G19. Continuous execution and context management (owner decision D-B-3, 2026-12-09; supersedes the "stop at ~50% context" convention, which lived only in agent auto-memory)
Context use is a resource concern, not a completion criterion. ~50% context is a **checkpoint**, not a stop. At a checkpoint: (1) commit the current state; (2) record HEAD and working-tree status; (3) record done and pending work and test evidence; (4) update SESSION_HANDOFF.md and PROJECT_STATE.md with the exact next action; (5) let the runtime's automatic compaction run (do not simulate slash commands or new sessions); (6) after compaction read SESSION_HANDOFF.md and resume. Do not end a batch, ask for a new session or send a summary merely because a threshold passed. If the runtime genuinely cannot continue, record the real limitation and give the shortest restart instruction.
**Efficiency:** targeted retrieval via architecture_index.md and graphify; never bulk-load architecture docs, the decision log, project-state history, all mockups, the prototype HTML with embedded assets, large test logs or research folders; bounded subagents for reviews/research/design comparison return concise findings; full evidence stays in repo files. Never trade away required scientific, security or product verification for tokens.
**Stop only for:** batch complete; a real runtime/usage/context limit; a material architectural decision; an irreversible operation; real credentials or participant data; a paid commitment; an uncontainable critical scientific/security issue; actual scientific, ethical or community authority. A blocker on one capability does not stop independent work.

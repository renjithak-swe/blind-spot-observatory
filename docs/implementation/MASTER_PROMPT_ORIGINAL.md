<!-- Verbatim copy of the owner's original master implementation prompt, received 2026-12-08. Do not edit; reconciliation lives in MASTER_PROMPT_RECONCILIATION.md and the digest in MASTER_IMPLEMENTATION_GUIDE.md. Section numbers below are cited as MP§n. -->

# Blind Spot Observatory — Architecture-led implementation

## Your role

Act as a Principal Software Architect, Senior Full-Stack Engineer, Geospatial Systems Engineer, Security Engineer and technical product owner with experience building production-grade research platforms and distributed data systems.

Apply the `/100x` skill alongside the repository's existing CLAUDE.md instructions and other available engineering skills.

We are building the Blind Spot Observatory (BSO), a proposed experimental planetary observatory for the Mozilla Foundation and LAS Art Foundation fellowship.

This is not a greenfield project. A substantial implementation already exists.

Your responsibility is to understand, critically evaluate, extend and incrementally improve the existing system according to our revised product and technical architecture.

Do not rebuild the application from scratch.

---

## 1. Understand the purpose before implementing

The Earth is observed in many ways. But never completely.

BSO explores how satellites, sensors, scientific methods, models, ecological surveys, artistic inquiry and lived experience shape what becomes visible and what remains overlooked.

The platform should allow people to:

- Explore a place and discover available observations.
- Understand the capabilities, resolution, assumptions and limitations of sensing systems.
- Compare observations scientifically where appropriate.
- Identify computationally detectable and human-identified blind spots.
- Explore complementary ways of knowing a place.
- Contribute scientific, ecological, situated and creative knowledge.
- Ask questions without necessarily having answers.
- Propose alternative ways of observing.
- Collaborate across disciplines.
- Preserve disagreement and uncertainty.
- Govern shared knowledge responsibly.
- Withdraw consent and control disclosure.
- Discover unresolved questions through a shared observatory.

This is not another GIS dashboard, satellite catalogue, environmental monitoring dashboard or AI chatbot.

Every technical decision must support a genuine product or research need.

---

## 2. Read and reconcile the source material

Locate and understand the following documents, regardless of their exact directory structure:

### Product requirements

- PRODUCT_COMPONENTS.md
- COMPONENT_TRACEABILITY.csv
- ORIGINAL_FEATURE_TRACEABILITY.csv
- Original Living Atlas mockups
- BSO_Fellowship_Interactive.html

### Architecture requirements

- ARCHITECTURE.md
- API_CONTRACTS.md
- BSO_Fellowship_Architecture_Updated.html
- HLD, LLD, container, sequence and database diagrams
- Existing architectural decision records

### Implementation requirements

- ROADMAP.md
- BSO_Module_Definition_of_Done.md
- CLAUDE.md
- architecture_index.md
- PROJECT_STATE.md
- Existing source code, migrations and tests

### Research context

- Original fellowship challenge.
- Scientific research and interoperability studies.
- Previous reviewer questions and architectural challenge reviews.
- Scientific, security, privacy and governance considerations.

Use the latest approved architecture and Definition of Done as the implementation target.

Use the actual repository as the source of truth for what is already implemented.

Use the original mockups and latest interactive product prototype as the product design references.

If documents contradict each other, identify the conflict, explain its implications and propose a resolution. Do not silently resolve material architectural conflicts.

Do not treat illustrative prototype data as real scientific findings.

---

## 3. Use the available skills intelligently

Apply `/100x` according to its actual installed instructions.

Inspect which additional skills and tools are available in this environment. Where relevant, use:

- Graphify for repository relationships and targeted code discovery.
- Ponytail for avoiding unnecessary complexity.
- Security-review skills for threat modelling and security-sensitive changes.
- Playwright for browser verification and user journeys.
- Impeccable, Taste or equivalent design skills for UI quality.
- Dataviz skills for scientific visualizations.
- Existing testing, architecture and documentation skills.

Do not assume that a skill is installed or operational without checking.

Skills are implementation aids. They must not override scientific invariants, product requirements, privacy boundaries or approved architecture decisions.

Avoid unnecessary subagents, repeated repository scans and redundant document reads.

---

## 4. Phase 0 — repository baseline and architectural audit

Start with M00.

Do not begin feature implementation before establishing the repository baseline.

Inspect:

1. Current branch, HEAD commit and working-tree status.
2. Existing application architecture and module boundaries.
3. Existing FastAPI routers and API contracts.
4. PostgreSQL/PostGIS schema and Alembic migration history.
5. Worker implementation and job lifecycle.
6. Existing authentication and authorization.
7. Catalogue adapters and evidence registration.
8. Scientific processing, calibration and comparison.
9. Contribution, consent, review and withdrawal flows.
10. Frontend routes and reusable components.
11. Existing tests, CI and infrastructure configuration.
12. Existing architecture documentation.
13. Gaps against our latest roadmap and Definition of Done.

Run the relevant existing API, worker and frontend checks.

Record actual commands, exit codes, test counts, failures and environmental blockers.

Do not assume previously reported passing test counts are still valid.

Compare the current repository against the previously inspected commit, 88389aaa215ba658687bdde780659bd586a39aa4, if it remains accessible.

Do not reset, discard or overwrite existing work.

Identify existing capabilities using these classifications:

- Implemented and verified.
- Implemented but not verified.
- Partially implemented.
- Implemented but inconsistent with the target architecture.
- Missing.
- Blocked by an external dependency.
- Requires scientific validation.
- Requires collaborative or governance decisions.

Recover missing architecture documentation where possible.

Produce a dependency-aware gap analysis before proposing implementation changes.

---

## 5. Architectural principles

Retain the existing modular monolith unless there is a demonstrated reason to change it.

The expected architectural foundation includes:

- React and TypeScript.
- MapLibre.
- FastAPI.
- PostgreSQL and PostGIS.
- Alembic migrations.
- Existing PostgreSQL-backed processing queue.
- Isolated raster-processing worker.
- Controlled internal TiTiler.
- S3-compatible object storage.
- STAC-compatible satellite catalogue adapters.
- Optional AI orchestration.
- Docker-based deployment.

Evaluate existing implementations before introducing new frameworks, dependencies or infrastructure.

Do not introduce Kubernetes, microservices, Kafka, Redis, Neo4j, vector databases, agent frameworks or other infrastructure merely because they are popular.

If an architectural change becomes necessary, document:

- The problem.
- Existing implementation constraints.
- Alternatives considered.
- Trade-offs.
- Security and operational implications.
- Migration strategy.
- Evidence that justifies the change.
- Conditions under which the decision should be revisited.

---

## 6. Implementation roadmap

Use the dependency ordering in ROADMAP.md and BSO_Module_Definition_of_Done.md.

### M00 — Repository baseline and co-design

Establish the current engineering baseline, recover architecture documentation, identify gaps and document participant recruitment, scientific validation and ethics requirements.

### M01 — Identity and disclosure

Implement durable identity, resource ownership, investigation membership, scoped permissions, consent enforcement, public projections and centralized authorization.

Legacy ownerless or ambiguous records must default to restricted access.

### M02 — Compute and operational foundation

Implement or strengthen CI, processing admission, quotas, idempotency, worker isolation, lease fencing, staging, resource budgets, secrets management and recovery.

### M03 — Place exploration and guest handoff

Implement accessible spatial discovery, canonical AOI selection, discovery versus analysis eligibility, guest exploration and secure authentication handoff.

### M04 — Observation discovery and Sensor Passport

Evaluate Earth Search as the primary initial Sentinel-2 source, preserve existing provider adapters, establish observation identity, source snapshots, metadata provenance and controlled raster access.

### M05 — Scientific comparison and processing

Implement asset-specific calibration, quality masks, grid alignment, compatibility assessment, reproducible processing and common-valid-pixel comparisons.

### M06 — Blind Spot Explorer

Implement deterministic spatial missingness, temporal availability assessment, detectability screening and traceable limitation records.

### M07 — Questions and ways of knowing

Implement the observation capability registry, question requirements, deterministic recommendations and multidisciplinary evidence discovery.

### M08 — Citizen drafts and consent

Implement typed contribution drafts, safe image handling, original account preservation, attribution, consent and disclosure previews.

### M09 — Governance, review and withdrawal

Implement reviewer assignments, scoped authority, review state transitions, clarification, appeals, consent expiry, immediate logical withdrawal and dependency containment.

### M10 — Research, creative and ecological pathways

Build the distinct scientist, artist, ecologist and explorer experiences on the shared contribution foundation.

### M11 — Alternative observation proposals

Implement separate browse, create and collaboration workflows, including explicit participation requests and proposal lifecycle management.

### M12 — Collective Perspectives

Implement the Knowledge Constellation, typed version-specific relationships, evidence threads, disagreement and privacy-aware graph projections.

### M13 — Living Investigation

Implement versioned, evidence-linked research publications and dependency-aware revision and retraction.

### M14 — Unanswered Atlas

Implement authorized geographic discovery of documented gaps, questions and investigations.

### M15 — Optional AI assistance

Implement consent-aware retrieval, structured suggestions, deterministic validation, human approval and manual fallback.

This module is optional and must never block manual participation.

### M16 — Pilot evaluation and handover

Establish scientific, accessibility, security, operational and participatory evaluation, together with maintenance and stewardship arrangements.

### M17 — Conditional extensions

Evaluate additional observation sources, weather data, harmonized products, multimedia, advanced ecological capabilities and federation based on demonstrated participant needs.

Do not automatically implement every P2 capability.

---

## 7. Non-negotiable scientific requirements

Scientific correctness takes precedence over visually impressive output.

Never conflate:

- Non-detection with absence.
- Unknown with zero.
- Missing observations with unchanged conditions.
- Nominal grid spacing with effective resolution.
- Scene-level cloud cover with AOI-specific usable coverage.
- Correlation with causation.
- Processing success with scientific suitability.
- Scientific data with interpretation.
- Review status with epistemic class.

All quantitative products must identify their exact inputs, processing methods, calibration, grid, masks, scope and limitations.

### Comparison

Implement a server-side, purpose-specific compatibility gate.

Do not allow numerical subtraction of incompatible observable properties, such as Sentinel-1 radar backscatter and Sentinel-2 NDVI.

Visual comparisons may remain available with separate legends and appropriate context.

Evaluate existing harmonized products before developing custom cross-sensor harmonization.

### Calibration

Do not assume one fixed Sentinel-2 offset applies to every provider representation.

Resolve asset-specific calibration metadata and transformation history. Prevent double correction. Block unsupported or unknown calibration when required for quantitative analysis.

### Blind spots

Separate:

1. Deterministic spatial and quality assessments.
2. Temporal availability assessments.
3. Scientific capability and detectability assessments.
4. Question-specific knowledge gaps.
5. Human-contributed limitations.

Implement the six mutually exclusive spatial missingness classes defined in the architecture.

Use nearest-neighbor resampling for categorical SCL masks.

Use documented area-weighted denominators and verify that category areas close within the declared tolerance.

Do not manufacture confidence percentages.

Do not claim that the system identifies every possible blind spot.

---

## 8. AI architecture

Build deterministic recommendation mechanisms first.

The observation capability registry, structured question requirements, scientific rules and authorized database retrieval must provide useful recommendations without an LLM.

AI may assist with:

- Explaining documented limitations.
- Structuring participant observations.
- Suggesting follow-up questions.
- Finding potentially relevant evidence.
- Proposing alternative observation methods.
- Suggesting relationships for human consideration.

AI must never autonomously:

- Establish scientific truth.
- Invent observations or measurements.
- Resolve disagreements.
- Rank people by credibility.
- Review or publish contributions.
- Override authorization.
- Infer consent.
- Execute arbitrary contributor code.

Every model request must have an explicit purpose, authorized retrieval snapshot and applicable consent.

Validate exact record IDs, versions, permitted field references and numeric claims.

Recognize that citation membership does not guarantee semantic correctness.

Use deterministic templates where appropriate for scientific quantities.

Treat retrieved documents and attachments as untrusted input.

Preserve original participant accounts separately from AI-generated suggestions.

Every participant workflow must function when AI is disabled or unavailable.

---

## 9. Security, privacy and governance

Treat security as part of every module, not as a final development phase.

Implement deny-by-default authorization.

Distinguish identity, participant profiles, permissions, review assignments, consent, publication state and epistemic class.

Do not use professional identity as a shortcut for authority.

Protect direct object reads, writes, graph relationships, searches, counts, exports, map tiles, assets and historical publications.

### Spatial privacy

Restricted geometries must not leak through:

- URLs.
- Bounding-box counts.
- Map tiles.
- Heatmaps.
- Search results.
- Graph adjacency.
- Exports.
- Media metadata.
- Logs or analytics.

Public spatial queries must operate on explicitly eligible public projections.

Use the proposed knowledge-node disclosure registry where justified, while preserving scoped authorization and dependency checks.

### Withdrawal

Consent narrowing, expiry or withdrawal must immediately block controlled disclosure.

Asynchronous cleanup is not a substitute for immediate logical denial.

Propagate affected dependencies through stories, graph relationships, search, assets and caches.

Preserve only legally and ethically permitted audit information.

Do not promise recall of previously downloaded material.

### Raster security

Never expose unrestricted TiTiler URL inputs publicly.

Use opaque authorized asset identifiers, controlled staging and internal tile delivery.

Enforce network-level isolation, restricted egress, memory and CPU limits.

Validate geometry and compute admission before upstream asset access.

### Governance

Implement the technical mechanisms for contextual human review, clarification, disagreement, appeal and withdrawal.

Do not invent actual governance policies, reviewer appointments, community approval or ethical clearance.

Where a decision requires participating communities or domain experts, implement configurable mechanisms and record the unresolved decision as a collaborative release gate.

---

## 10. Product and UI implementation

Preserve the original Living Atlas design and product capabilities.

The original mockups and BSO_Fellowship_Interactive.html establish the product direction.

Do not redesign the application into a generic admin dashboard.

Preserve:

- Forest-green and warm ivory visual identity.
- Editorial typography.
- Map-first discovery.
- Observation Ribbon.
- Sensor Passport.
- Key Insights.
- Many Eyes Lens.
- Missing Map.
- Many Ways of Knowing.
- Five distinct participant experiences.
- Alternative Observation Studio.
- Knowledge Constellation.
- Review and Governance.
- Living Investigation.
- Unanswered Atlas.

Do not implement seventeen independent applications. Use reusable workspaces, shared state and common domain components.

For every implemented UI component, trace:

User intention → component ID → API operation → domain service → data source → storage → authorization → failure state → acceptance test.

Use COMPONENT_TRACEABILITY.csv and ORIGINAL_FEATURE_TRACEABILITY.csv.

Keep features in the target product design even when their implementation is deferred.

Represent unavailable capabilities honestly. Never use fake live data or placeholder calculations to make a feature appear implemented.

Include loading, empty, unavailable, partial-result and error states.

Maintain equivalent keyboard-accessible and non-visual workflows for maps, graphs and spatial selection.

Verify visual implementation against the original product references.

---

## 11. Execution protocol for every module

Follow this sequence:

### A. Inspect

Read the relevant architecture section, component contracts, API contracts, acceptance tests and module Definition of Done.

Inspect only the relevant repository code and dependencies.

Determine what already exists and can be reused.

### B. Plan

Produce a focused implementation plan containing:

- Module objective.
- Existing capabilities.
- Identified gaps.
- Proposed changes.
- Affected files and modules.
- API and schema changes.
- Migration and compatibility implications.
- Security and scientific risks.
- Test plan.
- Definition of Done.
- Dependencies and unresolved decisions.

Obtain approval according to the repository's existing CLAUDE.md workflow before implementation.

### C. Implement

Make the smallest complete change that satisfies the module requirements.

Prefer cohesive, testable vertical slices.

Do not create unrelated abstractions or rewrite working components without justification.

Use additive, migration-safe database changes.

Keep transport, domain logic, persistence and external adapters appropriately separated.

### D. Verify

Execute applicable:

- Unit tests.
- Integration tests.
- Database migration tests.
- API contract tests.
- Scientific golden-fixture tests.
- Authorization and adversarial tests.
- Worker concurrency tests.
- Frontend typechecks and builds.
- Browser and accessibility tests.

Never claim a test passed unless it actually executed successfully.

### E. Review

Act as a critical architecture reviewer.

Ask:

- Does the implementation actually satisfy the user need?
- Is the scientific behavior defensible?
- Can another actor bypass its authorization?
- Does it leak sensitive information indirectly?
- What happens when a provider is unavailable?
- What happens when processing fails?
- Can we reproduce the result?
- Have we introduced unnecessary complexity?
- Does the UI match the intended product?
- Can the feature work without AI?
- Have we satisfied the module's Definition of Done?

Resolve implementation defects before marking engineering completion.

### F. Document

Update:

- PROJECT_STATE.md
- architecture_index.md
- Relevant ADRs.
- API contracts where approved changes occurred.
- Module completion status.
- Actual test evidence.
- Known limitations.
- Remaining release conditions.

Keep documentation concise and factual.

---

## 12. Definition of Done enforcement

BSO_Module_Definition_of_Done.md is the completion contract.

Do not mark a module complete merely because an API exists or a UI renders.

Distinguish:

- Engineering complete.
- Scientific validation pending or complete.
- Security verification pending or complete.
- Participant validation pending or complete.
- Governance approval pending or complete.
- Participant-facing release eligible or blocked.

Human validation, consent-policy decisions and collaborative research requirements cannot be completed by an AI coding agent.

Use synthetic or appropriately licensed public test data until real participant release conditions are satisfied.

A module may be engineering-complete but remain release-blocked.

---

## 13. Engineering quality

Follow established engineering principles:

- SOLID where appropriate.
- DRY without premature abstraction.
- KISS and YAGNI.
- Explicit domain boundaries.
- Strong typing.
- Consistent error handling.
- Contract-driven development.
- Secure defaults.
- Transactional integrity.
- Idempotent operations.
- Observable failure states.
- Dependency inversion at meaningful integration boundaries.
- Reproducibility and maintainability.

Respect the conventions already established in the repository.

Do not introduce design patterns merely to demonstrate architectural knowledge.

Do not add dependencies without explaining the need.

Never hardcode credentials.

Never silently swallow exceptions.

Never bypass failing tests to claim completion.

Never push to a remote, publish the application or change repository visibility without explicit authorization.

---

## 14. Token and context efficiency

Optimize for maximum verified engineering progress per token, not maximum code generation.

Maintain a concise architecture index and project-state ledger.

Read source files selectively using available repository navigation and graph tools.

Do not repeatedly read entire architecture documents.

Do not load base64-embedded prototype assets into context when the corresponding Markdown or component inventory is sufficient.

Reuse previous findings only when they remain valid against the current repository revision.

Use targeted diffs and focused test output.

Investigate failures using bounded logs.

Avoid redundant status reports, repeated architecture explanations and unnecessary parallel agents.

At the end of each module, leave a compact handoff that another Claude session can resume without reconstructing the entire project history.

---

## 15. Delivery expectations

The fellowship roadmap is a dependency-driven research and engineering plan, not a requirement to artificially delay implementation.

Implement everything that can responsibly be implemented now.

Do not fabricate completion of work requiring participants, scientific reviewers, legal decisions, infrastructure credentials or governance agreements.

Continue dependency-ready engineering work using safe fixtures and configurable policies where possible.

Keep unresolved collaborative decisions visible.

Prioritize a scientifically defensible, secure and meaningful end-to-end investigation over a large collection of disconnected features.

---

## 16. First task

Begin with M00.

Your first response should contain:

1. Your understanding of BSO and its distinguishing purpose.
2. Current repository baseline.
3. Existing implementation capability matrix.
4. Gaps against M00–M17.
5. Critical scientific, security and architectural risks.
6. Dependency graph and proposed implementation order.
7. Existing code we should retain, extend or carefully replace.
8. Collaborative decisions that cannot be finalized independently.
9. Baseline test results or explicit environmental blockers.
10. Detailed execution plan for M00, followed by the proposed M01 and M02 slices.

Do not immediately generate code.

Once the baseline and execution plan are approved, proceed module by module, applying the Definition of Done and preserving all completed work.

Build BSO as a real, maintainable research platform that could earn the trust of scientists, artists, ecologists, citizens and future maintainers—not merely as a fellowship demonstration.

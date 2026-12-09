# BSO module Definition of Done

Proposed acceptance criteria; not completion claims. Use with the architecture dossier and dependency roadmap. All modules require recorded test execution, documented scope, failure states and review of applicable release conditions.

## All modules with user-facing functionality (added D-VS-1, 2026-12-09)

These conditions add to each module's own criteria below. They apply to M03–M14 and to any user-facing part of M15–M17. A backend-complete module with missing required screens remains **product-incomplete**.

- All applicable original product components are accounted for in `COMPONENT_TRACEABILITY.csv`.
- The intended screens or workspaces are implemented and reachable; navigation works.
- Components are mounted and use the actual API.
- Relevant user actions work.
- Scientific and provenance information is displayed.
- Permission boundaries are enforced in the UI and the API.
- Loading, error, empty and unavailable states are handled.
- Responsive and accessible interaction is verified (keyboard, non-drag and touch alternatives for spatial input).
- The browser journey is tested against the real application.
- Design fidelity to the original mockup is reviewed with screenshots.
- Traceability is updated.

Track separately: engineering infrastructure · backend · frontend · integrated product · release readiness (MASTER_IMPLEMENTATION_GUIDE G17).

## M00 — Baseline & co-design

**Priority:** M00 P0  
**Dependencies:** none

An inspectable starting point, and a pilot question people actually want to investigate.

### What must work

- Pin current HEAD; map existing routes, migrations, tests and original screen requirements. Recover or document missing architecture files.

- Run API, worker and web checks; record commands, exit status, failures and migration baseline without claiming a pass.

- Document recruitment, consent/ethics approach and pilot scope with interested participants; record unanswered decisions and ADR changes.

### Evidence to retain

Commit and capability inventory, test ledger, agreed research question or explicit recruitment blocker.

### Release condition

No real participant data before an agreed ethics and safety process.

**Related acceptance tests:** T25, T27, T36

## M01 — Identity & disclosure

**Priority:** M01 P0  
**Dependencies:** M00

A participant can own a draft without exposing it to another account or guest.

### What must work

- OIDC/BFF, actor and membership, scoped review access and centralized policy checks operate end to end; legacy ownerless data defaults to quarantine.

- Exercise two accounts, guest and assigned reviewer across direct reads/writes, exports, graph, tiles and aggregate paths. Hidden objects return indistinguishable 404s.

- Consent and parent scope are enforced server-side; restricted assets use authenticated delivery, not public presigned URLs.

### Evidence to retain

Migration report, access matrix, adversarial integration tests and policy ADR.

### Release condition

Consent and role semantics must be agreed before collecting sensitive records.

**Related acceptance tests:** T09, T25, T31, T32

## M02 — Compute & operational foundation

**Priority:** M02 P0  
**Dependencies:** M00

The system rejects work it cannot safely execute, before asset I/O.

### What must work

- CI runs on the actual development branch and covers API, worker, frontend build and migrations. Secrets are externalized.

- Enforce geometry, raster-window, input-byte, queue, concurrency and wall-clock budgets with atomic reservation and idempotency.

- Simulate lost leases, worker crash and retry; stale attempts cannot publish canonical objects. Restore a backup and verify the withdrawal ledger before serving.

### Evidence to retain

CI run, concurrency tests, resource benchmark and timed restore record.

### Release condition

Initial limits are provisional until benchmarked; no persistent guest jobs.

**Related acceptance tests:** T01, T07, T08, T25, T26

## M03 — Place exploration & handoff

**Priority:** M03 P0  
**Dependencies:** M01,M02

A guest can select a place, understand scale and save the same exploration after sign-in.

### What must work

- Map and non-drag AOI controls produce the same validated canonical geometry. City-scale catalogue discovery and small-area analysis are distinct.

- Validate map/list/keyboard flows, request cancellation and stale response suppression when the AOI changes.

- Login handoff is explicit, one-time and short-lived; cancellation, expiry, wrong account, shared-device clearing and competing revisions are tested.

### Evidence to retain

Recorded guest journey, accessibility test and AOI/handoff integration results.

### Release condition

Agree search provider terms, language and non-visual alternatives with participants.

**Related acceptance tests:** T01, T24, T30, T31

## M04 — Observation discovery & Sensor Passport

**Priority:** M04 P0  
**Dependencies:** M03,M02

A real Sentinel-2 observation can be discovered, inspected and rendered with known provenance.

### What must work

- Evaluate the primary Earth Search source using live smoke and fixtures; record license, product/baseline, exact source snapshot and asset representation.

- Provider errors, truncated search, no matches and unsupported source remain distinct; duplicate acquisitions do not erase product differences.

- Serve approved staged assets via authorized internal TiTiler, block arbitrary URLs and remote tiler egress; test burst panning and resource limits.

### Evidence to retain

Real catalogue trace, passport, asset checksum and tile/egress tests.

### Release condition

Release only for source representations whose access and calibration are understood.

**Related acceptance tests:** T02, T03, T22, T30

## M05 — Scientific comparison & processing

**Priority:** M05 P0  
**Dependencies:** M04,M02

A quantitative comparison is reproducible and only runs for an eligible method.

### What must work

- Validate asset-specific scale/offset (including pre-adjusted data), nodata, native grid, mask policy and common valid-area support against golden arrays.

- The server evaluates measurement compatibility; visual optical/radar comparison has separate legends and numerical subtraction is blocked.

- Persist exact evidence/AOI/method versions, grid, masks, environment, output hash and stats; replay within declared tolerance or explicitly mark missing original inputs.

### Evidence to retain

Golden raster suite, method profile, actual bounded comparison and manifest/replay report.

### Release condition

Scientific reviewer validates the method; cross-zone or unvalidated harmonization stays unavailable.

**Related acceptance tests:** T04, T05, T07, T33, T34

## M06 — Blind Spot Explorer

**Priority:** M06 P0  
**Dependencies:** M05

A user can inspect where observations are unusable and why, without a fabricated confidence score.

### What must work

- Derive six exclusive missingness classes using versioned QA policy, nearest-neighbor 20 m SCL expansion, footprint and weighted AOI intersections; close the area partition within documented tolerance.

- Distinguish incomplete catalogue search, no usable observation and unknown quality. Detectability screening is not a detection probability.

- Persist each assessment with method, denominator, scope, exact evidence and mask asset; present map and textual alternative. Keep contributed limitations separate.

### Evidence to retain

Golden mask/area fixtures, assessment record and expert-reviewed limitation examples.

### Release condition

Validate scientific thresholds with domain experts; no claim to detect every blind spot.

**Related acceptance tests:** T02, T06, T24, T27, T33

## M07 — Questions & ways of knowing

**Priority:** M07 P0  
**Dependencies:** M06

A documented limitation leads to an open question and plausible complementary methods, without requiring AI.

### What must work

- Version the observable capability registry and question requirements; each match has method, conditions and source reference.

- Distinguish a potential method from an actual retrieved dataset or active proposal; unknown coverage is not evidence of absence.

- Complete question and recommendation flows in manual mode, retain edits, explain limitations in accessible language.

### Evidence to retain

Reviewed capability entries, deterministic examples and participant teach-back.

### Release condition

Agree the question framing and relevant knowledge pathways with participants.

**Related acceptance tests:** T15, T24, T27

## M08 — Citizen drafts & consent

**Priority:** M08 P0  
**Dependencies:** M01,M07

A person can record an observation in their own words and choose what can be disclosed.

### What must work

- Save typed drafts with ownership and revisions; preserve original text, approximate time and evidence links without inventing scientific findings.

- P0 image upload accepts only bounded JPEG/PNG; isolate decode, strip EXIF by re-encoding, reject malformed or oversized input and keep quarantine private.

- Disclosure preview matches server-authorized projection; consent, attribution, precision and revision digest are explicit; workflow is complete with AI off.

### Evidence to retain

Draft-to-preview test, ownership tests, upload fixtures and participant-reviewed form.

### Release condition

No public release until M09; consent language and visibility options need co-design.

**Related acceptance tests:** T09, T11, T21, T24, T35

## M09 — Governance, review & withdrawal

**Priority:** M09 P0  
**Dependencies:** M08,M01

A contribution is published only through an authorized, contextual review and can be withdrawn.

### What must work

- Review assignment identifies actor, exact revision and policy version; reject self-approval, forged role and stale decisions. Provide clarification and appeal.

- Consent narrowing, expiry and withdrawal deny controlled reads immediately; outbox tracks dependent suppression, redaction and cleanup.

- Exercise current/historical publications, search, graph, counts and restricted asset ranges; verify restart/replay and retention policy.

### Evidence to retain

Review and appeal record, withdrawal drill, authorization suite and steward workload assessment.

### Release condition

Real stewards, conflict/appeal process, rights and staffing agreed before public pilot.

**Related acceptance tests:** T09, T10, T17, T18, T26, T32

## M10 — Research, creative & ecological pathways

**Priority:** M10 P1  
**Dependencies:** M08,M09

All five participation categories have meaningful, distinct experiences on a shared contribution foundation.

### What must work

- Scientist links exact evidence, method and versioned external artifacts; checksum verification state explicit, no executable hosting.

- Artist records rights, attribution and interpretation; accessible media references/transcripts, no unapproved derivative or AI use.

- Ecologist records survey effort, method, target and non-detection vs unknown; sensitive geometry protected. Explorer can ask without an answer. Test keyboard and manual workflows with relevant users.

### Evidence to retain

Participant-reviewed tasks, typed-schema fixtures and scientific/rights/privacy review.

### Release condition

Each pathway releases only after its own co-design and safety gate; advanced audio belongs to M17.

**Related acceptance tests:** T12, T13, T14, T15, T24, T35

## M11 — Alternative observation proposals

**Priority:** M11 P0 basic/P1  
**Dependencies:** M07,M09

A person can browse, propose or offer help without being enrolled by browsing.

### What must work

- Create proposal from question, limitation or contribution; keep method, feasibility, ethics, resources and expected outcome explicit.

- Browse existing ideas and submit an explicit participation request; validate permission, idempotency, approval, rejection, withdrawal and leave.

- Basic P0 proposal works before advanced P1 comments and milestones; scoped collaboration and lifecycle checks prevent false active research claims.

### Evidence to retain

End-to-end browse/create/help tests and participant task observations.

### Release condition

Collaborative activity requires actual agreement, not simulated membership.

**Related acceptance tests:** T16, T28

## M12 — Collective Perspectives

**Priority:** M12 P1  
**Dependencies:** M09,M10,M11

Different accounts and claims can coexist in a traceable, accessible relationship view.

### What must work

- Render exact version nodes and typed, attributed edges with rationale; changes make prior relations stale rather than silently rewriting them.

- Filter eligible nodes and edges before graph counts and search; private/withdrawn records do not leak through adjacency.

- Provide navigable text relationship view; keep disagreement visible and AI-proposed edges unconfirmed until explicit human approval.

### Evidence to retain

Graph privacy/relationship integration tests, revision examples and accessible view.

### Release condition

Relationship terminology and review responsibilities validated with participants.

**Related acceptance tests:** T09, T19, T24

## M13 — Living Investigation

**Priority:** M13 P1  
**Dependencies:** M12,M09

A reader can follow a published inquiry and trace its claims without exposing restricted evidence.

### What must work

- Story revisions contain typed blocks linked to exact eligible evidence/claim versions, scope and limitations; unsupported quantitative blocks cannot publish.

- Unanswered questions, disagreement and proposed work are distinguishable from findings. Preserve attribution and license.

- Consent changes suppress affected current and historical story blocks; uncertain dependency fails closed, with permitted audit trace and review for retraction/revision.

### Evidence to retain

Sample eligible story, dependency and retraction tests, provenance and scientific review.

### Release condition

Only participant-approved eligible content may appear in a real publication.

**Related acceptance tests:** T10, T29

## M14 — Unanswered Atlas

**Priority:** M14 P1  
**Dependencies:** M13,M01

The public can discover eligible inquiries without mistaking lack of participation for lack of environmental concerns.

### What must work

- Search and map only authorized generalized public projections; counts, tiles, bookmarks and exports do not expose private records.

- Separate documented gaps, inquiry status, observation availability and participation; no invented global coverage or popularity ranking.

- Empty regions explain no eligible published inquiries or unassessed scope. Exercise inference attempts and withdrawals from atlas/search.

### Evidence to retain

Pilot atlas with eligible records and adversarial spatial/query tests.

### Release condition

Generalization and geographic publication scope agreed with stewards; no unrestricted global launch.

**Related acceptance tests:** T09, T23, T24

## M15 — Optional AI assistance

**Priority:** M15 optional P1  
**Dependencies:** M08,M07,M01

Assistance is useful without becoming an authority or a dependency.

### What must work

- Consent and authorization checked before retrieval and before returning; exact record/version/field membership verified, numbers from deterministic values.

- Use typed suggestions with manual accept/edit/reject; block invalid IDs, unsupported causal statements, injection and quota abuse. No write or publication tools.

- Turn AI off or simulate failure and complete all manual pathways; evaluate usefulness, language and errors with participants.

### Evidence to retain

Manual-vs-assisted task evidence, provider/consent ADR, grounding and failure tests.

### Release condition

Optional: defer if benefit, privacy or operational cost is not established.

**Related acceptance tests:** T20, T35

## M16 — Pilot evaluation & handover

**Priority:** M16 P1  
**Dependencies:** M09 + enabled modules

The pilot has evidence of usefulness and a realistic plan for ongoing care.

### What must work

- Evaluate actual participant tasks and scientific replay, accessibility, disclosure and review workloads; record limitations and negative results as well as successes.

- Measure compute, storage, egress, latency and reviewer time; rehearse incident response, backup restore and withdrawal propagation.

- Document deployment, maintenance, data/code ownership, retention and stewardship transition. Record actual approval or defer public release.

### Evidence to retain

Evaluation report, measured operating budget, runbooks, restore/incident evidence and handoff agreement.

### Release condition

A closed pilot or deferred public launch is valid if safety or participation capacity is not established.

**Related acceptance tests:** T26, T27, T28, T34, T35

## M17 — Conditional extensions

**Priority:** M17 P2  
**Dependencies:** evidence of need + relevant gates

Only expand a capability when there is an identified participant need and a safe, validated method.

### What must work

- Evaluate each proposed source/media separately: CDSE fallback, radar visual, HLS, weather/context, audio, advanced ecology or federation. Document purpose, licensing, measurement semantics and failure states.

- Validate relevant alignment/calibration, privacy, media isolation, performance and access controls before enabling each extension.

- Record measured costs and usability against the existing workflow; defer unsupported extensions and show honest availability states in original screens.

### Evidence to retain

Capability-specific ADR, fixtures/live smoke where appropriate, benchmark, partner/expert feedback and explicit go/no-go.

### Release condition

P2 is conditional, not a promise to integrate all sources or host large media within the fellowship.

**Related acceptance tests:** T02, T03, T05, T13, T14, T22, T34
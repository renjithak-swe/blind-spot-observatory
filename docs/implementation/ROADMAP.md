# Dependency-driven product and fellowship delivery plan v2

This replaces v1 backlog for design priority; preserve actual repo tests and migration history. Release gates, not promises of dates. M00 is first; do not implement all screens as separate apps. Co-design runs throughout, with agreed participant consent, compensation/accessibility and local languages; no partner is claimed secured. Numerical defaults and science policies require benchmark/review. P0 engineering foundation + one vertical slice; P1 five validated pathways and pilot commons; P2 conditional extensions. Optional AI never gates manual flow.

![Module dependencies](diagrams/dependencies.svg)

| Module / priority | Depends on | Scope, components and implementation outcome | Gate and evidence |
|---|---|---|---|
| M00 P0 | none | Checkout current HEAD, compare pinned 88389aaa, recover architecture docs, run migrations/tests, baseline source and user research. Confirm pilot question with actual participants; record ADR decisions. | Test ledger real exit status; research ethics and recruitment plan; no invented users. |
| M01 P0 | M00 | OIDC/BFF, actor/membership, consent/public disclosure registry, RLS, legacy quarantine; G04, ES/ME/IV; policy central service. | Two actors + guest/assigned reviewer matrix all direct and aggregate paths; no private leak. |
| M02 P0 | M00 | CI default branch, API/web/worker checks, queue fencing/staging, quotas, secrets, resource profiles, backup restore; JB0/JB1/JB2. | Race and crash tests, admission before I/O, tested restore, measured budgets. |
| M03 P0 | M01,M02 | 01/02, accessible place broker, canonical AOI, memory-first handoff and area eligibility, responsive shell. | City discovery vs small analysis distinction, keyboard selection, OAuth abort/expiry/multi-tab. |
| M04 P0 | M03,M02 | 03, one primary Earth Search S2 C1 evaluated, source identities, STAC snapshots, passports, staged approved previews, internal tile resolver; OB/EV. | Actual source smoke and license review, no double offsets, no remote tiler egress, panning load test. |
| M05 P0 | M04,M02 | 03A, calibration adapter, native UTM grid, method profiles, CP0, immutable manifests and common masks; bounded authenticated computation. | Golden raster QA/calibration fixture, replay scope, unsupported mixed observable blocked. |
| M06 P0 | M05 | 04 deterministic blind spot runs, area partition, temporal query completeness and detectability; BL. | 6-state area closure, 20m QA expansion, unknown state; expert review of scientific scope. |
| M07 P0 | M06 | 05/11, versioned observable capability registry, question requirements and deterministic recommendations; Q/CT. | Available vs potential method distinct; no false knowledge completeness, no AI required. |
| M08 P0 | M01,M07 | 06/07/P, typed drafts, P0 image sanitizer and external research refs, consent preview; DR/UP/AR/CN. | Malformed image, EXIF, ownership, original text, preview digest and revision tests. |
| M09 P0 | M08,M01 | 14/M/R/W reviewer assignment, state machine, consent expiry, withdrawal immediate gate + outbox and appeals. | Actual governance co-design and staffing; no self-approval/stale decision; withdrawal on every controlled path. |
| M10 P1 | M08,M09 | 08/09/10/11 role-adaptive extensions, shared form schema, ecological survey events and accessible creative media. | Co-design tasks with relevant participants; no executable uploads or unvalidated species claim. |
| M11 P0 basic/P1 | M07,M09 | 12/12A/B/C browse/help/create, participation requests, scoped comments/milestones. | Browse not join, explicit offer/approval/withdraw; ethics and stage checks. |
| M12 P1 | M09,M10,M11 | 13 actual version nodes/edges and text alternative, explicit relation assertion; no graph DB. | Hidden edge/count tests, revision stale marker and disagreement preserved. |
| M13 P1 | M12,M09 | 15 story block publication, dependency closure, revision/withdrawal guard. | Exact evidence refs, blocked dependencies and old-version leak tests. |
| M14 P1 | M13,M01 | 16 pilot atlas public projection only, generalized geography and no global assessment. | No invented global pins; region empty semantics; aggregation privacy adversarial tests. |
| M15 optional P1 | M08,M07,M01 | AI suggestion tasks, authorized retrieval snapshot, consent, structured output and human decision. | AI disabled all pathways complete; wrong ID, injection, unsupported claim, quota and withdrawal tests. |
| M16 P1 | M09 + enabled modules | Pilot deployment, evaluation, security/science/accessibility reviews, review capacity, cost and stewardship handoff. | Participant outcomes, review policy adoption, restore/incident drill, reproducible documentation. |
| M17 P2 | evidence of need + relevant gates | Secondary providers, radar visual, HLS, weather/model/context, short audio, advanced ecology and federation. | Separate source/media ADR and validated need; no default global ingestion or raw video. |

## Twelve months (relative to fellowship start)
| Month | Dependency-ordered engineering | Participatory / evidence gate |
|---|---|---|
| 1 | M00 baseline and product component review; prototype task tests | Agree real research question, pilot scope, community recruitment, scientific and ethics needs; document changes. |
| 2 | M01/M02 secure identity, queue, CI, migration and operational guardrails | Co-design consent, visibility and stewardship; no real sensitive data until safety gate. |
| 3 | M03/M04 guest exploration, primary source and passport | Validate map and keyboard tasks; actual source fixture/live smoke and license, tile resource test. |
| 4 | M05/M06 compatibility and deterministic coverage audit | Scientific reviewer checks calibration/masks/area, replay; demonstrate one real bounded analysis. |
| 5 | M07/M08 question pathways, citizen notebook and safe image | Participant feedback on language, uncertainty, privacy, manual workflows. |
| 6 | M09/M11 basic proposal and governance | Governance workshop, assign actual stewards/appeal roles, withdrawal drill, go/no-go public pilot. |
| 7 | M10 scientist and artist, M15 optional bounded AI experiment | Research reproducibility references and creative rights co-design; manual workflow first. |
| 8 | M10 ecology/explorer, accessibility and local language | Survey semantics and sensitive locations with domain participants; no required advanced feature. |
| 9 | M11 collaboration/M12 relationships | Test explicit browse/help/create, scoped offers and evidence relationships. |
| 10 | M13/M14 eligible publication and pilot atlas | Public release only if real governance and privacy gates pass; no fabricated coverage. |
| 11 | M16 field evaluation and operations; M17 only if justified | Participant-led prioritization, actual cost and review workload, incident and restore drill. |
| 12 | M16 sustainability, documentation and handoff | Publish community-approved findings/limitations, reusable open components where permitted, maintenance and ownership agreement. |

## Acceptance catalogue (implement alongside components)
| Test | Scenario / assertion | Modules |
|---|---|---|
| T01 | 741 km² illustrative city: discovery allowed, no job, refine to <=25km²; invalid/spiky geometry rejected before upstream calls | M02/03 |
| T02 | provider timeout, truncation, not configured, no matches distinct; no silent secondary fan-out | M04/06 |
| T03 | same acquisition different provider/baseline/asset representation grouped but never merged; unchanged snapshot idempotent | M04 |
| T04 | calibrated raw and pre-offset assets produce expected reflectance; nodata, denominator zero, negative policy; missing metadata blocks | M05 |
| T05 | mixed radar/optical numeric difference rejected; valid visual independent legend | M05 |
| T06 | synthetic SCL 20m nearest to 10m; six mutually exclusive weighted classes sum to AOI within tolerance, boundary/unknown handled | M06 |
| T07 | worker A lease expires, B publishes, A cannot commit canonical pointer, stale staging cleanup | M02/M05 |
| T08 | idempotency duplicate + changed payload conflict, quota transaction and global budget | M02 |
| T09 | actor A vs B private direct GET, graph edge, atlas counts, search, tiles, export, URL and consent writes; indistinguishable 404 | M01/M09/M12/14 |
| T10 | consent withdrawal/expiry/parent scope narrowing blocks current & historical stories, graph, search, ranges, caches; uncertain dependency suppress parent | M09/M13 |
| T11 | citizen approximate time and original account accepted, no unsupported pollution claim | M08 |
| T12 | science external commit/DOI with unverified checksum label, no fetch/execute | M10 |
| T13 | artist no derivative/AI reuse, rights and transcript; public only if consent & review | M10 |
| T14 | ecological non-detection needs survey/target/effort; unknown != zero; protected geography | M10 |
| T15 | open question without answer and AI disabled valid, recommendation potential != available | M07/M10 |
| T16 | browse proposal no join; duplicate pending offer idempotent, rejection/withdraw/leave | M11 |
| T17 | forged reviewer role, self-review, conflict denied; exact assignment | M09 |
| T18 | stale review after revision blocked; private clarification/appeal | M09 |
| T19 | hidden graph endpoints removed before count; edge explicit rationale, AI not automatic | M12 |
| T20 | AI off/no consent no model call; invalid ID/version/path, unsupported causal statement/injection discarded, manual form | M15 |
| T21 | oversized/malformed image/decompression bomb/EXIF; quarantine not served, sanitized output, no code/video | M08 |
| T22 | tile proxy URL injection, redirect/private/IPv6 rebind, internal-only tiler, panning burst, cgroup OOM bounded | M04 |
| T23 | public atlas no eligible inquiries means no published records, not no concerns | M14 |
| T24 | keyboard AOI and pointer non-drag, screen reader table/map/graph equivalent, contrast/mobile and focus | all UI |
| T25 | migrate 0019 with legacy ownerless records, deny by default, rollback/restore and FK constraints | M01/M02 |
| T26 | DB/worker restart, outbox replay, provider outage, restore withdrawal ledger before serving | M02/M09/M16 |
| T27 | participants distinguish observations/limitations/alternative ways of knowing, actual teach-back | M03–07 |
| T28 | participants identify browse/help/new idea without instruction; no commitment until request | M11 |
| T29 | unsupported quantitative story block denied; unresolved questions retained | M13 |
| T30 | stale async responses after AOI change ignored, request cancellation, time budget | M03/04 |
| T31 | OAuth cancel/abandon 15m expiry, shared device clear, no geometry URL or identity provider payload, wrong account no restore, multi-tab CAS | M01/03 |
| T32 | public S3 presigned access not used for restricted downloads; authenticated range revoked after withdrawal, in-flight limit disclosed | M01/09 |
| T33 | SCL scene-level cloud metric never used as AOI percent; area weight not pixel count; cross-zone rejects | M05/06 |
| T34 | pinned manifest reproduces stored result, changed inputs new fingerprint; original byte unavailable marks replay limitation | M05 |
| T35 | exact same manual submission journey with AI provider off, no hidden dependency | M08/M10 |
| T36 | every revised prototype link resolves, fixture badge persists, 25 main/supporting views and two area-state frames, no external calls; Figma hotspot routes match | design handoff |

Test layers: pytest domain rules + PostGIS integration/migrations; worker golden raster arrays/COG and concurrency; mocked provider contract fixtures + opt-in live smoke; API auth/contract and security matrix; Playwright keyboard navigation and accessibility, real assistive tech; load tests per budget; scientific review independent calculations; participant evaluation and governance tabletop. Run actual commands `uv run pytest apps/api/tests/ -q`, `uv run pytest worker/tests/ -q`, `npm run typecheck`, `npm run build` from web, verify current repo configuration. Do not assert pass until exit 0 recorded. Actual production targets after baseline: define p95 latency, error budget, backup RPO/RTO (initial 24h/4h proposal), queue age, provider error, reviewer capacity. Measure CPU/RAM, egress, storage, review time and translation/compensation. Stop expanding scope if capacity/benefit not established. 

## Implementation handoff
1. Read v2 component IDs and ADRs, current repository CLAUDE.md; inspect and map current HEAD before editing. Pin test evidence. Reconcile existing APIs rather than duplicating modules.
2. Implement M00–M02 first in small reviewed changes. Produce ADR and threat model for identity/disclosure, queue and tile egress. Do not expose public writes or real participant data until gates.
3. Build one vertical slice M03→M07 with actual bounded evidence and blind spot calculation; then one safe citizen contribution and withdrawal M08/M09, basic proposal M11. Rest only after validation.
4. For each component row, implement schema/domain tests first; map operation ID to actual endpoint, migrations, frontend behavior including empty/error/unknown, permissions and accessibility. Add traceability row to project-state ledger. If requirement cannot be achieved, document blocker, no mock data fallback in live.
5. At every gate update architecture index, project state, ADR, test commands/results, risks and participant feedback. Plan before coding; no unrelated rewrites or unapproved pushes. Preserve manual paths and evidence invariants. 

## v2.1 original-design release policy
Do not equate P0 scope with final visual scope. Keep the original main screens and use honest capability states. M03 includes map style controls, source summary, accessible drawing and original city discovery CTA; M04 includes original source list and observation ribbon; M05 includes visual swipe/opacity and approved analytical products; M06 includes original Missing Map panels and typed gauges; M07 includes deterministic insights and recommendations; M10 includes original scientific pixel inspector and creative/ecology tools when validated; M11 retains proposal discovery cards; M12–M14 retain graph, review, living publication and world atlas. M17 integrates extra sensor families and media incrementally after capability-specific gates. Do not claim a capability is implemented merely because a visual affordance exists. Test each original feature in ORIGINAL_FEATURE_TRACEABILITY.csv, not only the simplified v2 prototype. T36 in v2 refers to earlier simplified prototype verification; it is not evidence for this original-screen package.

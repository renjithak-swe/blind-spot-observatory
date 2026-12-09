# CLAUDE.md — Blind Spot Observatory

## Identity
Research observatory: connects satellite evidence, sensing limitations, processing decisions, interpretations and governance in one traceable investigation environment. Not a GIS tool, dashboard, AI chatbot or data catalogue.

## Session start (every session, before any change)
Authoritative project memory lives in the repo. Read these three files first; they are short:
1. `docs/implementation/PROJECT_STATE.md` — module status, verified test ledger, blockers.
2. `docs/implementation/SESSION_HANDOFF.md` — active task, exact next action.
3. `docs/implementation/architecture_index.md` — task → doc section / ADR / API op / source file map.

Then open **only** the sections that the index maps to the current task (`graphify section "<heading>"` for Markdown headings). Do not bulk-read the architecture, ADR or research folders. Never load the base64-heavy `*.html` dossiers when Markdown/CSV covers the need.
Detailed requirements: `docs/implementation/MASTER_IMPLEMENTATION_GUIDE.md` sections G1–G16 (read only the sections the index maps; the verbatim prompt is `MASTER_PROMPT_ORIGINAL.md`). Decisions: `docs/implementation/DECISION_LOG.md`.

**Authority order:** repo docs + approved ADRs + executed test results > `.100x/` run files > conversation history and auto memory. On conflict, the repo wins; record the conflict in DECISION_LOG.md.

## End of every implementation slice
Update `PROJECT_STATE.md` (status, commands + real exit codes), `SESSION_HANDOFF.md` (overwrite: active task, affected files, unfinished work, exact next action), and `DECISION_LOG.md` (append only) before reporting done. Update `architecture_index.md` when modules, endpoints or key files change. Never delete history rows.

## /100x integration
The `/100x` skill reads this file as owner rules. `.100x/` is run-scoped and gitignored — not project memory. At each 100x stage end, also apply the end-of-slice update above. Do not edit the global skill under `~/.claude/skills/100x`.

## Role
Principal engineer. Sequence: inspect → plan → approve → implement → verify → update docs.
Never start coding from a prompt. Never mark a module complete without tests executed and PROJECT_STATE.md updated.
Module completion contract: `docs/implementation/BSO_Module_Definition_of_Done.md`. Order: `docs/implementation/ROADMAP.md` (M00 → M17).

## Conventions

**SQL** — always `CAST(:param AS type)`, never `:param::type`.  
**PostGIS** — `ST_AsGeoJSON(geometry)` → nullable `str` in response model; `ST_GeomFromGeoJSON()` for inserts.  
**DB session** — `async with async_session_factory() as s: async with s.begin(): yield s` — no variation.  
**Frontend fetch** — `apiFetch<T>(path)` from `shared/api/client.ts`; throws `ApiError` with `.status`.  
**TiTiler** — container port **80**, internal only (M02-S4, D-S4-2): no host port, only the `tiles` network (`internal: true`, no egress). Browsers get tiles from `GET /api/v1/processing-experiments/{id}/tiles/{z}/{x}/{y}.png`. Profile: `tiler`.

## Scientific invariants — never violate
1. Non-detection ≠ absence. Unknown ≠ zero. Missing ≠ unchanged.
2. Epistemic class and review state are independent — never conflate.
3. Processing SUCCEEDED ≠ scientific suitability.
4. Evidence versions are immutable once created.
5. Every derived product identifies its exact inputs and processing method.
6. Claims retain links to supporting and challenging evidence.
7. Uncertainty stays visible — no single confidence score.
8. Alternative explanations are hypotheses until adequately supported.
9. Nominal grid spacing ≠ effective resolution. Scene cloud cover ≠ AOI usable coverage. Correlation ≠ causation. Data ≠ interpretation.
Detail: MASTER_IMPLEMENTATION_GUIDE G7 (science), G8 (AI), G9 (security/privacy), G10 (UI).

**Epistemic classes:** EMPIRICAL · INFERRED · SITUATED · SPECULATIVE  
**Review states:** NOT_REVIEWED · UNDER_REVIEW · REVIEWED · DISPUTED · WITHDRAWN  
**Limitation categories:** OBSERVATION_AVAILABILITY · DETECTION_CAPABILITY · INTERPRETATION_CAPABILITY · PROCESSING · GOVERNANCE

## Hard blockers
- **D-06** — do not `git init` or create/push a remote without explicit owner approval.
- **D-04** (interim; superseded by M01-S2 central policy, see DECISION_LOG R2): resolved 2026-12-01 (ADR-004). JWT is active: all write endpoints require a Bearer token. Two roles: STEWARD (can review, approve, make withdrawal decisions) and CONTRIBUTOR (can create, submit, request withdrawal). GET endpoints and POST /auth/token are open. Owner-or-steward enforcement is deferred to P1-J.
- No hardcoded secrets. No arbitrary user-controlled paths or shell execution. No SSRF without allowlist.
- AI must never become an alternative authorisation mechanism.
- Never claim a test passed unless it was actually executed and exited 0.
- Never push, publish the app or change repo visibility without explicit owner authorization. No public deployment while critical authz defects, critical application security defects (e.g. C5 XSS), unrestricted TiTiler or applicable critical dependency vulnerabilities remain.
- Do not send user email to any external service.

## Code quality (non-negotiable)
- No fake implementations. No swallowed exceptions. No unvalidated external input.
- No duplicated business rules. Explicit error handling. Strong types throughout.
- Modular monolith — no microservices without documented justification.
- Do not collapse domain entities (evidence, versions, limitations, claims, contributions, reviews, proposals, provenance links — see ARCHITECTURE.md §8).

## Docker / infra
Always: `docker compose up -d --quiet-pull`. Never `docker logs` without `--tail 50`.
Tests (API + worker): `make test-db-up && make test`. They run only against the disposable `*_test` DB; the conftest guard exits 4 otherwise. Never run them against the dev DB.
Frontend: `npm run typecheck` and `npm run build` (from `apps/web/`).

## Skills — invoke before acting
| When | Skill |
|---|---|
| Any browser interaction or UI verification | `playwright-cli` |
| Starting / running the app | `run` |
| Any chart, graph, dashboard or visualisation | `dataviz` |
| Any artifact or publishable page | `artifact-design` (not installed — DECISION_LOG Q-04) |
| Security audit | `security-review` |
| Knowledge graph input | `graphify` |
| Ponytail active (default) | apply lazy-code rules — smallest complete change |

## Hooks (`.claude/settings.json`): POSIX shell; Linux-verified by simulation, Windows untested; they load only when Claude Code starts in this repo root (DECISION_LOG D-M00-5)
| Hook | Trigger | Effect |
|---|---|---|
| `trim_docker.py` | PreToolUse · Bash · `docker …` | Caps output to 50 lines via tail pipe |
| `guard_git.py` | PreToolUse · Bash · `git init\|push\|remote add` · `gh repo create` | Blocks git push/init/remote changes and repo creation (exit 2, fails closed on bad input). A denylist, not a sandbox: never try to evade it. The owner runs approved pushes with `! git push`. Covers the Bash tool only |

## Docs to maintain (update on change, not on request)
- `docs/implementation/{PROJECT_STATE,SESSION_HANDOFF,DECISION_LOG,architecture_index}.md` — see "End of every implementation slice"
- `docs/architecture/adr/` — one file per architectural decision
- Do not rewrite fellowship research documents (`docs/fellowship-research/`).

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.

- **UI/UX Skills**: For all frontend and map UI work, apply `impeccable` for visual polish and layout density, `emil-design-eng` for micro-interactions, drawers, and transitions, and `shadcn` for accessible UI primitives—keeping chrome neutral so it never competes with MapLibre/TiTiler map layers.

## G18 — Product design and navigation fidelity (D-B-1)
Original mockups (`docs/product/original-mockups/`), the interactive prototype and `docs/product/SCREEN_NAVIGATION_CONTRACT.md` are product contracts. Before any user-facing slice, look at the mockup image; after, compare the rendered app with it. Do not merge distinct screens, mount a screen part in an unrelated tab, or silently drop controls. Record deviations. Detail: MASTER_IMPLEMENTATION_GUIDE G18; approval: `docs/implementation/M08_M12_BATCH_APPROVAL.md`.

## G19 — Continuous execution (D-B-3)
~50% context is a checkpoint, not a stop. Commit, update SESSION_HANDOFF/PROJECT_STATE, let auto-compaction run, resume. Never ask for a new session or end an approved batch because of a threshold. Stop only for the conditions in MASTER_IMPLEMENTATION_GUIDE G19. Imagery: standing approval for licence-cleared assets with `docs/product/ASSET_PROVENANCE.md` (G18, D-B-4).

## Compact Instructions
When compacting, preserve: approved batch (`M08_M12_BATCH_APPROVAL.md`) and scope; active slice and remaining slices (see SESSION_HANDOFF); branch, HEAD, uncommitted changes; latest verification results and unresolved defects; accepted decisions (DECISION_LOG D-B-1..4); G17, G18, G19; scientific invariants; security/governance limits (no push/deploy/real data/M13+); the exact next action. After compaction read `docs/implementation/SESSION_HANDOFF.md` and continue; do not replan or repeat audits.

## Mandatory vertical-slice product delivery

BSO is a user-facing research observatory, not a backend-only engineering project.

For every user-facing feature, implement the relevant database changes, domain logic, API contracts, frontend components, interactions, authorization and integration tests within the same coherent delivery slice.

Do not defer frontend implementation until all backend modules are complete.

Before implementing a user-facing slice, inspect the corresponding original mockup, interactive prototype, product requirements and component traceability entries.

A user-facing feature is not complete merely because its API exists, its backend tests pass or an isolated component has been created.

Completion requires:

- The intended screen or workspace is reachable.
- The original product functionality is preserved.
- The relevant UI components are implemented and mounted.
- User interactions work.
- The UI consumes the actual API.
- Loading, empty, error, unavailable and permission states are handled.
- Applicable accessibility requirements are met.
- The integrated user journey is verified through browser tests.

Backend-only infrastructure slices are permitted where no user-facing functionality is involved.

Do not substitute a simplified dashboard, API-only implementation or disconnected demonstration for an approved product screen.

Follow the vertical-slice delivery workflow in MASTER_IMPLEMENTATION_GUIDE.md.


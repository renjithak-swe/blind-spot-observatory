# CLAUDE.md — Blind Spot Observatory

## Identity
Research observatory: connects satellite evidence, sensing limitations, processing decisions, interpretations and governance in one traceable investigation environment. Not a GIS tool, dashboard, AI chatbot or data catalogue.

## Session start
**Always read first:** `docs/implementation/architecture_index.md`
Module map, key type shapes, gotchas, open decisions, test commands — do not re-read individual source files when this index covers the question.
Current epic status and test counts: `docs/implementation/PROJECT_STATE.md`.

## Role
Principal engineer. Sequence: inspect → plan → approve → implement → verify → update docs.
Never start coding from a prompt. Never mark a module complete without tests executed and PROJECT_STATE.md updated.

## Conventions

**SQL** — always `CAST(:param AS type)`, never `:param::type`.  
**PostGIS** — `ST_AsGeoJSON(geometry)` → nullable `str` in response model; `ST_GeomFromGeoJSON()` for inserts.  
**DB session** — `async with async_session_factory() as s: async with s.begin(): yield s` — no variation.  
**Frontend fetch** — `apiFetch<T>(path)` from `shared/api/client.ts`; throws `ApiError` with `.status`.  
**TiTiler** — container port **80**, host port **8080**: `"127.0.0.1:8080:80"`. Profile: `tiler`.

## Scientific invariants — never violate
1. Non-detection ≠ absence. Unknown ≠ zero. Missing ≠ unchanged.
2. Epistemic class and review state are independent — never conflate.
3. Processing SUCCEEDED ≠ scientific suitability.
4. Evidence versions are immutable once created.
5. Every derived product identifies its exact inputs and processing method.
6. Claims retain links to supporting and challenging evidence.
7. Uncertainty stays visible — no single confidence score.
8. Alternative explanations are hypotheses until adequately supported.

**Epistemic classes:** EMPIRICAL · INFERRED · SITUATED · SPECULATIVE  
**Review states:** NOT_REVIEWED · UNDER_REVIEW · REVIEWED · DISPUTED · WITHDRAWN  
**Limitation categories:** OBSERVATION_AVAILABILITY · DETECTION_CAPABILITY · INTERPRETATION_CAPABILITY · PROCESSING · GOVERNANCE

## Hard blockers
- **D-06** — do not `git init` or create/push a remote without explicit owner approval.
- **D-04** — resolved 2026-12-01 (ADR-004). JWT is active: all write endpoints require a Bearer token. Two roles: STEWARD (can review, approve, make withdrawal decisions) and CONTRIBUTOR (can create, submit, request withdrawal). GET endpoints and POST /auth/token are open. Owner-or-steward enforcement is deferred to P1-J.
- No hardcoded secrets. No arbitrary user-controlled paths or shell execution. No SSRF without allowlist.
- AI must never become an alternative authorisation mechanism.
- Never claim a test passed unless it was actually executed and exited 0.
- Do not send user email to any external service.

## Code quality (non-negotiable)
- No fake implementations. No swallowed exceptions. No unvalidated external input.
- No duplicated business rules. Explicit error handling. Strong types throughout.
- Modular monolith — no microservices without documented justification.
- Do not collapse domain entities; see architecture_index §Domain for the full list.

## Docker / infra
Always: `docker compose up -d --quiet-pull`. Never `docker logs` without `--tail 50`.
Worker tests: `uv run pytest worker/tests/ -q`. API tests: `uv run pytest apps/api/tests/ -q`.
Frontend typecheck: `npx tsc --noEmit` (run from `apps/web/`).

## Skills — invoke before acting
| When | Skill |
|---|---|
| Any browser interaction or UI verification | `playwright-cli` |
| Starting / running the app | `run` |
| Any chart, graph, dashboard or visualisation | `dataviz` |
| Any artifact or publishable page | `artifact-design` |
| Security audit | `security-review` |
| Knowledge graph input | `graphify` |
| Ponytail active (default) | apply lazy-code rules — smallest complete change |

## Hooks active (`.claude/settings.json`)
| Hook | Trigger | Effect |
|---|---|---|
| `trim_docker.py` | PreToolUse · Bash · `docker …` | Caps output to 50 lines via tail pipe |
| `guard_git.py` | PreToolUse · Bash · `git init\|push` | Blocks unless command is explicitly approved in the prompt |

## Docs to maintain (update on change, not on request)
- `docs/implementation/architecture_index.md` — module map; update when adding modules, endpoints or changing key types
- `docs/implementation/PROJECT_STATE.md` — epic status, test counts, service states; update after every deliverable
- `docs/architecture/adr/` — one file per architectural decision
- Do not rewrite fellowship research documents (Folder A).

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.

- **UI/UX Skills**: For all frontend and map UI work, apply `impeccable` for visual polish and layout density, `emil-design-eng` for micro-interactions, drawers, and transitions, and `shadcn` for accessible UI primitives—keeping chrome neutral so it never competes with MapLibre/TiTiler map layers.


# Master prompt reconciliation (2026-12-08)

Compares the original prompt ([MASTER_PROMPT_ORIGINAL.md](MASTER_PROMPT_ORIGINAL.md), MP§n) with CLAUDE.md, MASTER_IMPLEMENTATION_GUIDE (prior version), PROJECT_STATE, SESSION_HANDOFF, DECISION_LOG, architecture_index, ROADMAP, the DoD, ADRs A01–A18 and M00_REPORT. Result: the guide was rewritten as a digest (G1–G16). CLAUDE.md got four invariants and two rules. Q-01 is closed.

## 1. Already present
| MP | Where it already was |
|---|---|
| §4 baseline audit, real commands and exit codes, compare against 88389aa | M00_REPORT, PROJECT_STATE ledger (HEAD = 88389aa) |
| §5 modular monolith, no popularity-driven infra | CLAUDE.md §Code quality; ARCHITECTURE §3 |
| §6 module list and order | ROADMAP, DoD (same M00–M17) |
| §7 core invariants (non-detection, unknown, missing, success ≠ suitability, review ≠ epistemic) | CLAUDE.md invariants 1–3, 2 |
| §7 six missingness classes, SCL nearest-neighbour, area denominators | ARCHITECTURE §5.3–5.4, A16, T06/T33 |
| §8 AI optional, never authorises | CLAUDE.md hard blockers; A12; ROADMAP M15, T20/T35 |
| §9 identity/disclosure/withdrawal, raster isolation | ARCHITECTURE §4.3, §6; A06, A09, A10, A18 |
| §10 preserve original screens, honest capability states | ROADMAP §v2.1 policy; PRODUCT_COMPONENTS; traceability CSVs |
| §11 inspect → plan → approve → implement → verify → document | CLAUDE.md §Role; previous guide §2 |
| §13 no secrets, no swallowed exceptions, no push without approval | CLAUDE.md hard blockers, D-06 |
| §14 index-first, selective reads, compact handoff | CLAUDE.md §Session start; SESSION_HANDOFF |

## 2. Missing requirements added
| Added | To |
|---|---|
| Purpose statement and "not a …" list (MP§1) | Guide G1 |
| Eight-class capability classification (MP§4) | Guide G4; inventory legend mapping |
| ADR content template for architecture changes (MP§5) | Guide G5 |
| Invariants: nominal grid ≠ effective resolution; scene cloud ≠ AOI coverage; correlation ≠ causation; data ≠ interpretation (MP§7) | CLAUDE.md invariant 9 + Guide G7 |
| Five separate blind-spot assessment kinds; no manufactured confidence; no "all blind spots" claim (MP§7) | Guide G7 |
| AI may / must never lists; per-request purpose, snapshot and consent; validation rules (MP§8) | Guide G8 |
| Spatial-privacy leak channels; withdrawal propagation; raster controls; governance-as-mechanism (MP§9) | Guide G9 |
| Preserve-list of named product surfaces; component traceability chain; required UI states (MP§10) | Guide G10 |
| Plan template; review questions (MP§11 B/E) | Guide G11 |
| Six completion dimensions (MP§12) | Guide G12; PROJECT_STATE §Completion dimensions |
| Never publish or change repo visibility (MP§13) | CLAUDE.md hard blockers |
| Do not load base64-heavy HTML (MP§14) | CLAUDE.md §Session start; Guide G14 |
| Release restriction (owner 2026-12-08 §11) | Guide G9; PROJECT_STATE |

## 3. Conflicts and resolutions
| # | Conflict | Implication | Resolution |
|---|---|---|---|
| R1 | Inventory used 4 statuses (verified/partial/missing/unsafe); MP§4 has 8 classes | Inconsistent reporting | Adopt MP§4. "unsafe" maps to "inconsistent with target". Existing rows kept, legend extended |
| R2 | CLAUDE.md D-04: global STEWARD/CONTRIBUTOR roles grant review authority. MP§9/A18: scoped assignments; identity ≠ authority | Today's code contradicts the target | D-04 stays the **current interim behaviour** and is marked as superseded by M01-S2 (central policy, assignments). No code change until that slice |
| R3 | MP: "apply /100x". The 100x CLI is not installed, and the skill commits every stage while the owner requires approval before commits | Workflow ambiguity | Owner rules win (D-M00-6). 100x discipline applied by hand: decision rows, STATE, judge rounds |
| R4 | MP§5/§9 + A06: internal TiTiler only. Code: browser → TiTiler with `url=` (C3) | Raster SSRF and egress risk | Implementation gap. Owner sequence M02-S4. **R4a:** ROADMAP puts the "internal tile resolver" in M04. Resolution: network isolation, egress and limits in M02-S4; the opaque authorised asset resolver needs M01-S3 (authz) and M04 (asset identity), so it finishes in M04 |
| R5 | MP§2 "latest approved architecture"; all ADRs say *Proposed* | No formally approved target | Treat A01–A19 as the target baseline. Divergence needs an ADR. Owner review of ADR status opened as **Q-13** |
| R6 | MP§16 "first response: no code" vs owner's later approval of environment and test changes | Sequence | The owner's later instructions supersede for M00; already done |
| R7 | MP§10 "never fake data". `city-thumbnail.jpg` is shown as the "Area preview" and "Place" image for **any** selected place (`MapExplorePage.tsx:488,576`) | Misrepresents the capability | Recorded as defect **H7**; fix in M03 (or with the Q-10 asset slice if approved) |
| R8 | MP§6 M04 "Earth Search primary". Worker asset allowlist is Copernicus Data Space hosts only | Source mismatch | Implementation gap; M04 |
| R9 | CLAUDE.md "Folder A" research documents | Stale name | Means `docs/fellowship-research/`; wording fixed |
| R10 | MP§3 names "Taste"; CLAUDE.md names `artifact-design` | Neither installed | Use impeccable/frontend-design; Q-04 stays open |
| R11 | MP§11F document list omits SESSION_HANDOFF and DECISION_LOG | None: superset | Both kept (owner instruction 2026-12-08) |
| R12 | Owner slice order (M02-S1 → S2A → M01-S1..S3 → M02-S2B..S5) vs ROADMAP (M01 ∥ M02 after M00) | None: both depend only on M00 | Adopted. M02-S3 "guest abuse" precedes M03 guest flows; it covers existing open endpoints (`POST /search`) and is extended in M03 |

## 4. Updated references
- `MASTER_IMPLEMENTATION_GUIDE.md`: rewritten digest G1–G16, citing MP§n.
- `MASTER_PROMPT_ORIGINAL.md`: verbatim prompt (new).
- `CLAUDE.md`: invariant 9, publication/visibility blocker, base64-HTML rule, research-folder name, D-04 interim note.
- `architecture_index.md`: task → guide-section map.
- `DECISION_LOG.md`: Q-01 closed, R-conflicts recorded, Q-13 opened.
- `M00_CAPABILITY_INVENTORY.md`: MP§4 legend mapping, H7, C5.
- `adr/A19-identity-provider-direction.md`: Proposed (Q-09 direction).

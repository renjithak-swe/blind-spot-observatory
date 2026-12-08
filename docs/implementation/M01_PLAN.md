# M01 plan: identity, central policy, enforcement (S1–S3)

Approved scope: owner batch D-S1A-4. Direction: A19 (provider-independent OIDC, application-owned authorization), A09 (no custom passwords), ARCHITECTURE §6.2/§6.3. OIDC/BFF itself is **M01-S4, blocked on IdP selection (A19)**. It is not built here, and the Definition of Done records it as Blocked.

## Gaps today (M00 inventory)
- C1: every GET is open, with no ownership or visibility filter.
- C2: the reviewer role is client-supplied (`body.reviewer_role`).
- H1: static demo passwords are in `config.py` and compose.
- H2: any contributor can change any contribution.
- The JWT carries `role`, and `require_steward` trusts it.

## S1: identity and ownership
**Principal.** A verified `(issuer, subject)` pair. `authenticate()` is the only seam: today it verifies a BSO-issued HS256 token (`iss`, `sub`, `aud=bso-api`, `exp`); the S4 BFF session replaces it. The token carries **no role**. Every request maps `(iss, sub)` → `actor` and requires `status = ACTIVE`. Unknown identity, or an actor that is not active, gets 401.

**Tables** (migration 0020, additive only). Nothing is merged:
| Table | Meaning | Never |
|---|---|---|
| `actor` | app user id, display name, status `ACTIVE/SUSPENDED/DEACTIVATED`, deactivated_at | — |
| `actor_identity` | external identity, unique `(issuer, subject)` → actor | carries authority |
| `actor_perspective` | self-described perspectives (many per actor) | grants anything |
| `role_grant` | `STEWARD`, scope NULL = global or one investigation; granted_by, revoked_at | comes from the token or the IdP |
| `investigation_membership` | `EDITOR` / `VIEWER` per investigation; revoked_at | — |
| `reviewer_assignment` | actor × investigation × reviewer role label, valid_from/until, assigned_by, revoked_at | self-granted |

**Ownership.** Nullable `owner_actor_id` FK on `investigation`, `contribution`, `annotation`, `observation_proposal`. Reviews get `reviewer_actor_id` and withdrawal requests get `requested_by_actor_id`. Limitations, claims, comparisons, questions, processing and evidence links inherit their investigation's scope.

**Legacy data.** Existing rows keep `owner_actor_id = NULL` and are **quarantined**: readable only by a global steward and writable by nobody. No row is ever auto-assigned an owner. The visibility predicate is written so NULL cannot match any non-steward branch (`owner_actor_id = :actor`, which is never true for NULL, OR an active membership). A test proves it. The migration is checked inside `make migrate-roundtrip`: upgrade to 0019, insert one legacy row per owner-bearing table, upgrade to head, assert each row survives with a NULL owner, its FK resolves and no actor was created, then down/up. That proves the migration; quarantine itself is proved by the S2 policy matrix. Downgrading 0020 refuses while actors exist unless `BSO_ALLOW_DESTRUCTIVE_DOWNGRADE=1` (the Makefile sets it for the test DB only).

**Dev/test identity.** `POST /api/v1/auth/token` takes a username only. It works only when `DEV_AUTH_ENABLED=true` and `BSO_ENV` is `development` or `test`. It issues `iss=bso-dev` and provisions the actor on first use. Dev stewards come from `DEV_STEWARDS` (a list in config), never from a request field. Startup refuses `BSO_ENV=production` combined with dev auth, a dev issuer list or a JWT secret shorter than 32 bytes. With dev auth off and no OIDC, every protected route returns 401: fail closed. The static passwords are removed (H1).

## S2: central policy (`bso/policy.py`)
Deny by default; one module; transactional.
- **Visibility predicate.** One SQL fragment, used by every list and lookup: owner, active member, active reviewer assignment (whole investigation, D-M01-5) or global steward. Totals and pagination are computed after filtering, in SQL.
- **The 404 contract.** Can't see it → 404, identical to a missing id. Can see it but may not act → 403.
- **Write rule.** Owner or EDITOR. A global steward may take governance actions (review status, withdrawal decisions), not edit content. An assigned reviewer may review only inside the assignment's investigation and window, and the stored role label comes from the assignment (C2).
- **State changes** (consent, withdrawal, review, status) take `SELECT … FOR UPDATE` on the parent row inside the request transaction.
- **Publication eligibility.** Returns `False` for everything until M09 (fail-closed contract). Withdrawn contributions are hidden from everyone but global stewards at once.
- Epistemic class, review status, publication status and access permission stay separate fields and separate checks.
- **Matrix tests:** two owners, member, guest, assigned reviewer, expired or revoked reviewer, suspended actor, global steward, legacy row.

## S3: enforcement
- Every route gets an access class: `public` (catalogue discovery, health, dev token), `authenticated`, `owner/membership`, `reviewer`, `steward`, `internal`.
- A test walks `app.routes` and fails on any route without one, so the inventory cannot drift.
- Adversarial tests cover direct id, lists, counts, child-by-parent, graph and provenance traversal, and relationship endpoints, for horizontal and vertical escalation.
- When tests break, fix the fixtures, never the policy.

## Web
- The login form loses its password field (dev only).
- The token stays in `localStorage` until S4 cookies. That is a recorded gap.

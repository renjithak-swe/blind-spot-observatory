# A19 identity provider direction (extends A09)

**Status:** Accepted with validation conditions (D-F-7, owner 2026-12-08). **Initial provider: Auth0 free tier** (Q-09, D-F-1), Google + GitHub social login, behind the provider-independent BFF (A09). Not an irreversible dependency: BSO keeps (issuer, subject) → actor mapping and all authorisation. Conditions before participant release: free-tier limits, admin count, MFA availability, account recovery, privacy terms and DPA reviewed; real-tenant verification recorded (AUTH0_SETUP.md §9). The community authentication policy remains open. Previous: Accepted with validation conditions (D-S1-4, 2026-12-08). OIDC direction approved; provider not selected, no external IdP before a reviewed selection ADR. Was: Proposed, 2026-12-08 (owner direction Q-09). **The provider is not selected.** Do not deploy an external IdP until a reviewed ADR selects one.

## Decision (direction only)
1. **Provider-independent OIDC.**
   - Authorization Code + PKCE through a backend-for-frontend.
   - The server holds tokens; the browser gets an opaque `HttpOnly; Secure; SameSite` session cookie plus CSRF protection.
   - Validate issuer, audience, nonce and state. No tokens in `localStorage`.
2. **No custom password authentication** (A09). Revisit only through a reviewed ADR with a compelling reason.
3. **The application owns authorization data.** `actor`, profile and perspectives, `membership`, role grants, reviewer assignments and resource permissions live in BSO's database, keyed by `(issuer, subject)`. The IdP only authenticates. Switching IdPs re-links identities and changes no permission.
4. **Mapping IdP groups or claims to BSO authority is off by default.** Professional identity ≠ authority (MP§9).
5. **Local and CI testing:** a fake OIDC issuer in tests (signed test JWKS, no network). The provider-specific dev container is added after selection.

## Evaluation (inputs to the selection ADR; verify licence, cost and features at review time)
| Criterion | Keycloak (self-host) | Authentik (self-host) | Managed IdP (e.g. Auth0/Okta, Cognito, Entra External ID) | Custom auth |
|---|---|---|---|---|
| Security | Mature OIDC/SAML, wide scrutiny; we must patch it | Modern, smaller community; we must patch it | Vendor-operated security, MFA, breach detection | We own the whole attack surface. **Rejected** |
| Ops complexity | High: JVM, DB, upgrades, realm config | Medium: server + worker + DB/cache | Low | High, hidden |
| Privacy / data residency | Full control, data stays on our infra | Full control | Participant identity held by a third party (often outside the participants' region); needs consent text and a DPA | Full control |
| Participant accessibility | Themeable, i18n, passwordless/WebAuthn, social login | Flows/themes, passwordless | Polished hosted UI; customisation and languages vary by tier | Whatever we build |
| Hosting cost | Infra only (more RAM) | Infra only | Per-MAU pricing; free tiers have limits | Dev time |
| Portability | OIDC standard; export realms | OIDC standard | OIDC standard; user export varies | n/a |
| Maintainability | Large config surface | Moderate | Lowest | Lowest quality |
| Fellowship sustainability | Needs an ops owner after the fellowship | Needs an ops owner | Needs a budget owner after the fellowship | Not sustainable |

**Leaning (not a selection):** a self-hosted OIDC provider fits the privacy and participant-control needs if an operations owner exists (M16 stewardship). If nobody can maintain an IdP, a managed IdP with a DPA and region choice is the fallback. Selection depends on Q-06 (pilot community, consent and hosting), M16 stewardship, and budget.

## Implementation consequence for M01
M01-S1 to S3 (ownership, central policy, read/write enforcement) do not depend on the provider choice. They use the application-owned actor model behind an `authenticate()` seam. Today that is the existing JWT (D-04, interim). Later the OIDC BFF replaces it (M01-S4, after selection).

## Revisit when
The pilot community and hosting are known (Q-06), a stewardship owner exists, or the participant count or cost changes materially.

References: A09; RFC 9700 (OAuth security BCP); OpenID Connect Core 1.0.

# A09 auth

**Status:** Accepted with validation conditions (D-S1-4, 2026-12-08). Provider-independent OIDC (BFF, opaque session) and deny-by-default authz approved; IdP not selected (A19). Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Static JWT vs self-built passwords vs OIDC BFF

## Proposed decision and rationale

The inspected authentication is suitable for a demo, not for real contributor data. I would replace static users with OIDC authorization code/PKCE and an opaque server-session cookie, with CSRF, issuer/audience/nonce validation and membership and assignment checks. The choice of managed or self-hosted provider depends on hosting and participant consent. I would not build password storage ourselves.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#security)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R09: OAuth security BCP (RFC 9700)](https://datatracker.ietf.org/doc/html/rfc9700)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

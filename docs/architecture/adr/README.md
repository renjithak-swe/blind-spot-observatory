# Architecture decision records

Extracted from Chapter 02 of `BSO_Fellowship_Architecture_Updated.html`. A01–A18 retain the existing decision IDs, options and rationale. Statuses are mapped below (D-S1-4, updated by the owner's foundation approval D-F-7); none is a current implementation claim. A14 in the newer dossier supersedes the earlier prototype choice in v2.1. Keep existing repository ADRs and reconcile conflicts rather than overwriting.

- [A01 UI](A01-ui.md)
- [A02 API](A02-api.md)
- [A03 storage](A03-storage.md)
- [A04 place discovery](A04-place-discovery.md)
- [A05 EO sources](A05-eo-sources.md)
- [A06 raster](A06-raster.md)
- [A07 queue](A07-queue.md)
- [A08 geometry](A08-geometry.md)
- [A09 auth](A09-auth.md)
- [A10 disclosure](A10-disclosure.md)
- [A11 uploads](A11-uploads.md)
- [A12 AI](A12-ai.md)
- [A13 publication](A13-publication.md)
- [A14 prototype](A14-prototype.md)
- [A15 runtime](A15-runtime.md)
- [A16 Blind spot detection](A16-blind-spot-detection.md)
- [A17 Cross-sensor science](A17-cross-sensor-science.md)
- [A18 Governance authority](A18-governance-authority.md)
- [A19 Identity provider direction](A19-identity-provider-direction.md) (extends A09; initial provider Auth0, D-F-1)

## Status mapping (D-S1-4, 2026-12-08)

Statuses: Accepted / Proposed / Accepted with validation conditions / Pending collaborative decision / Superseded. An ADR containing open items is never marked plain Accepted; its conditions are listed. Accepted means an engineering target, not a claim of implementation, deployment or participant approval.

| ADR | Status | Scope accepted / open conditions |
|---|---|---|
| [A01](A01-ui.md) | Accepted with validation conditions | React + TS + MapLibre baseline approved; accessible UI still to be validated with participants |
| [A02](A02-api.md) | Accepted | FastAPI modular monolith; extract a service only after a measured bottleneck |
| [A03](A03-storage.md) | Accepted | PostgreSQL + PostGIS; JSONB only for snapshots/parameters; binaries in object storage |
| [A04](A04-place-discovery.md) | Proposed | geocoder broker and provider terms not yet decided |
| [A05](A05-eo-sources.md) | Proposed | primary source depends on real asset, calibration and licence checks |
| [A06](A06-raster.md) | Accepted with validation conditions | internal-only TiTiler, controlled asset resolution and bounded staging approved; remote dynamic COG access and load limits not validated |
| [A07](A07-queue.md) | Accepted with validation conditions | Postgres lease queue for bounded async processing approved; quotas, lanes and capacity to be measured (infra capacity not finalised) |
| [A08](A08-geometry.md) | Accepted with validation conditions | grid and equal-area weighting need scientific validation |
| [A09](A09-auth.md) | Accepted with validation conditions | provider-independent OIDC (BFF, opaque session) and deny-by-default authz approved; IdP not selected (A19) |
| [A10](A10-disclosure.md) | Accepted with validation conditions | consent enforcement and withdrawal propagation approved; spatial-privacy policy needs consultation |
| [A11](A11-uploads.md) | Proposed | upload limits and media lanes need capacity and safety tests |
| [A12](A12-ai.md) | Accepted with validation conditions | optional AI with manual fallback, no write tools, approved; AI provider/model not finalised |
| [A13](A13-publication.md) | Accepted with validation conditions | immutable versions + live withdrawal filtering approved; publication and story governance policy not finalised |
| [A14](A14-prototype.md) | Accepted for the prototype phase | revisit after participant validation |
| [A15](A15-runtime.md) | Proposed | infra topology, capacity and hosting not finalised |
| [A16](A16-blind-spot-detection.md) | Accepted with validation conditions | deterministic-first assessment approved; masks, denominators and thresholds need researcher review |
| [A17](A17-cross-sensor-science.md) | Accepted with validation conditions | harmonisation method (e.g. HLS) unvalidated; the optical-radar subtraction block stays enforced as a scientific invariant |
| [A18](A18-governance-authority.md) | Pending collaborative decision | reviewer selection, authority, appeals and compensation need co-design; no universal credibility score in any case |
| [A19](A19-identity-provider-direction.md) | Accepted with validation conditions | OIDC direction approved; initial provider Auth0 free tier (Q-09, D-F-1), conditions: limits, MFA, recovery, privacy/DPA, real-tenant verification; community auth policy open |

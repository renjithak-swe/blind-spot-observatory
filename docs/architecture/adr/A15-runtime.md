# A15 runtime

**Status:** Proposed (D-S1-4, 2026-12-08). Infra topology, capacity and hosting not finalised. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Kubernetes vs small container deployment

## Proposed decision and rationale

I would start with a small Linux host or managed database where appropriate, a reverse proxy, API, isolated fetcher and worker, internal tiler and object storage. A separate media lane is conditional. Pin images and digests after tests. Kubernetes can be reconsidered when the measured workload or operational requirements call for it; there is no fixed hosting vendor yet.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#system)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

No external reference listed for this decision in the dossier.

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

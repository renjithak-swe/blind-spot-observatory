# A10 disclosure

**Status:** Accepted with validation conditions (D-S1-4, 2026-12-08). Consent enforcement and withdrawal propagation approved; spatial-privacy policy needs consultation. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Dynamic six-way join per route vs scalar registry vs separate public projection

## Proposed decision and rationale

Rather than rely on every router to remember a six-way permission join, I would maintain a versioned knowledge_node registry and authorized public projection. Parent scope and consent are checked on writes, expiry at reads, and an indexed dependency guard handles withdrawal. The public database role cannot read private base tables. A scalar registry is not a replacement for private ACL checks.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#governance)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R08: PostgreSQL 16 row security](https://www.postgresql.org/docs/16/ddl-rowsecurity.html)
- [R13: GBIF sensitive species data](https://docs.gbif.org/sensitive-species-data-generalization/en/)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

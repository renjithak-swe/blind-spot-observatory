# A03 storage

**Status:** Accepted (D-S1-4, 2026-12-08). PostgreSQL + PostGIS; JSONB only for snapshots/parameters; binaries in object storage. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Postgres/PostGIS vs Mongo, Neo4j, Elasticsearch

## Proposed decision and rationale

PostgreSQL/PostGIS gives us spatial queries, relational constraints, row policy, full-text search and adjacency in one system. JSONB is useful for source snapshots, typed versioned content and parameters, not as a substitute for explicit relationships. Binary assets belong in object storage. I would evaluate a separate graph, vector or search engine only if real query patterns justify it.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#data)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R08: PostgreSQL 16 row security](https://www.postgresql.org/docs/16/ddl-rowsecurity.html)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

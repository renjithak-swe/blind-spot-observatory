# A02 API

**Status:** Accepted (D-S1-4, 2026-12-08). FastAPI modular monolith; extract a service only after a measured bottleneck. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

FastAPI modular monolith vs microservices

## Proposed decision and rationale

The existing FastAPI application is a useful foundation. I would keep Pydantic discriminated models, SQLAlchemy async/asyncpg and Alembic, organize logic into domain services and repositories, and run compute separately. Microservices would add deployment and consistency work without solving a current problem. I would extract a service only after measuring a bottleneck.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#system)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

No external reference listed for this decision in the dossier.

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

# A07 queue

**Status:** Accepted with validation conditions (D-S1-4, 2026-12-08). Postgres lease queue for bounded async processing approved; quotas, lanes and capacity to be measured (infra capacity not finalised). Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Postgres lease vs Celery/Redis/Kafka

## Proposed decision and rationale

The SQL queue already provides a useful starting point: SKIP LOCKED, lease generations and manifests. I would retain it, make quotas and reservations transactional, and separate preview and analysis lanes. Adding Celery/Redis or Kafka now introduces more failure modes. Reconsider the broker if queue age, throughput or workload isolation becomes a measured constraint.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#sequences)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

No external reference listed for this decision in the dossier.

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

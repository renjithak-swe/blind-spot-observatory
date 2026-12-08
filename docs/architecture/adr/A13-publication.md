# A13 publication

**Status:** Accepted with validation conditions (D-S1-4, 2026-12-08). Immutable versions + live withdrawal filtering approved; publication and story governance policy not finalised. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Mutable story vs immutable version plus live eligibility

## Proposed decision and rationale

A living investigation needs a history, but history must not become a way around withdrawal. I would keep story revisions and blocks logically immutable and filter each read against current disclosure epochs and dependencies. Access to historical versions is not permanent. Restricted data cannot be included in bulk publication.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#governance)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R10: S3 presigned URL documentation](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

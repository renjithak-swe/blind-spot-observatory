# A14 prototype

**Status:** Accepted for the prototype phase (D-F-7, owner 2026-12-08). Not a decision about the participant-facing product; revisit after participant validation. Previous: Proposed (D-S1-4, 2026-12-08). Prototype role depends on participant validation. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Existing static screenshot hotspots vs new rendered HTML vs Figma plugin

## Proposed decision and rationale

The original Living Atlas screens remain the visual references, while the native HTML companion is a way for reviewers to try the interactions. It uses synthetic fixtures, not a deployed backend. I would retain separate implementation contracts and validate the accessible React implementation with participants; a native Figma file is not a prerequisite for that work.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#overview)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

No external reference listed for this decision in the dossier.

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

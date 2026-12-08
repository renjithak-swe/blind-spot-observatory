# A01 UI

**Status:** Accepted with validation conditions (D-S1-4, 2026-12-08). React + TS + MapLibre baseline approved; accessible UI still to be validated with participants. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

React/MapLibre vs full GIS vs bespoke canvas

## Proposed decision and rationale

I would retain React, TypeScript, React Router, TanStack Query and MapLibre. We need spatial interaction, not a full GIS application. Native form controls and accessible SVG/list alternatives also avoid making canvas the only interface. CSS tokens keep the visual system consistent. A dedicated graph library can wait until the relationship layout or scale requires it.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#modules)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R11: WCAG 2.2: dragging movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

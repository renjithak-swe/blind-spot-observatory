# A04 place discovery

**Status:** Proposed (D-S1-4, 2026-12-08). Geocoder broker and provider terms not yet decided. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Direct Nominatim vs backend broker vs commercial geocoder

## Proposed decision and rationale

The browser should not call an unrestricted public geocoder. A small backend broker can enforce explicit submit, shared caching, attribution and the public Nominatim limit of one request per second across the application; no autocomplete on that service. Private draft text never enters a query. If terms or demand make this unsuitable, we can evaluate a paid or self-hosted service; coordinate and preset selection remain available.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#modules)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R12: Nominatim public usage policy](https://operations.osmfoundation.org/policies/nominatim/)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

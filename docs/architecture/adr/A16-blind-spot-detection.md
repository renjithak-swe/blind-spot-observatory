# A16 Blind spot detection

**Status:** Accepted with validation conditions (D-S1-4, 2026-12-08). Deterministic-first assessment approved; masks, denominators and thresholds need researcher review. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

LLM image interpretation vs universal ML detector vs deterministic assessment + attributed inquiry

## Proposed decision and rationale

Cloud and nodata can be assessed from raster and metadata rules. Question-specific limitations need a capability registry; omitted perspectives need participants. An LLM cannot infer all unknowns. ML may be useful for a defined target with training and validation data, but it is not a general blind-spot detector. I would review masks, area denominators and method thresholds with remote-sensing researchers.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#science)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R02: Sentinel-2 processing](https://sentiwiki.copernicus.eu/web/s2-processing)
- [R14: GBIF freshwater data publishing](https://docs.gbif.org/freshwater-data-publishing-guide/en/)
- [R15: W3C SOSA/SSN (2017 recommendation)](https://www.w3.org/TR/vocab-ssn-2017/)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

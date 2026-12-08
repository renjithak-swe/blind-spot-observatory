# A17 Cross-sensor science

**Status:** Accepted with validation conditions (D-F-7, owner 2026-12-08). Condition: harmonisation method (e.g. HLS) unvalidated; the optical-radar subtraction block stays enforced as a scientific invariant. Previous: Proposed (D-S1-4, 2026-12-08). Harmonisation method (e.g. HLS) unvalidated; the optical-radar subtraction block stays enforced as a scientific invariant. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Subtract aligned rasters vs build harmonization vs use validated product/method

## Proposed decision and rationale

Putting two rasters on the same grid does not make their measurements comparable. Visual comparison can use independent legends; numerical comparison needs matching observable semantics, calibration, grid and quality. I would evaluate NASA HLS for Landsat–Sentinel analysis rather than build harmonization immediately. Optical–radar subtraction is blocked. Reopen the decision for a validated method and real use case.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#science)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R02: Sentinel-2 processing](https://sentiwiki.copernicus.eu/web/s2-processing)
- [R04: NASA Harmonized Landsat Sentinel-2](https://science.nasa.gov/missions/landsat/a-new-and-improved-harmonized-landsat-and-sentinel-2-dataset/)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

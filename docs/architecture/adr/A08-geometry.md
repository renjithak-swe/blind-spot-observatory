# A08 geometry

**Status:** Accepted with validation conditions (D-F-7, owner 2026-12-08). Condition: grid and equal-area weighting need scientific validation before any result relies on them. Previous: Proposed (D-S1-4, 2026-12-08). Grid and equal-area weighting need scientific validation. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

native UTM vs global EPSG:6933 vs geographic raster

## Proposed decision and rationale

For Sentinel-2 P0, I would use a single-zone native 10 m UTM grid and compute equal-area weights for the AOI intersections independently. A geographic raster is not an equal-area denominator. Cross-zone quantitative requests are rejected initially. EPSG:6933 could be evaluated within its area of use after grid/area validation; polar and antimeridian cases need an explicit split or rejection policy.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#science)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R02: Sentinel-2 processing](https://sentiwiki.copernicus.eu/web/s2-processing)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

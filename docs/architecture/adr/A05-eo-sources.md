# A05 EO sources

**Status:** Proposed (D-S1-4, 2026-12-08). Primary source depends on real asset, calibration and licence checks. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Fan out CDSE and Earth Search vs one primary

## Proposed decision and rationale

Both CDSE and Earth Search are configured in the inspected code. For P0, I would evaluate Earth Search Sentinel-2 Collection 1 first because accessible COGs may reduce conversion work. This depends on a real asset, calibration and license check. Keep CDSE for evaluated fallback and interoperability, not automatic fan-out. A fallback must disclose provider status and preserve distinct product identity.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#science)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R01: STAC specification](https://stacspec.org/en/about/stac-spec/)
- [R16: Earth Search collection documentation](https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

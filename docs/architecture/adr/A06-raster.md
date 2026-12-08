# A06 raster

**Status:** Accepted with validation conditions (D-S1-4, 2026-12-08). Internal-only TiTiler, controlled asset resolution and bounded staging approved; remote dynamic COG access and load limits not validated. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

Browser full raster, dynamic remote GDAL, staged COG

## Proposed decision and rationale

I would stage bounded, verified public-source windows or COGs through a controlled fetcher in P0. TiTiler stays internal and serves only approved assets or permitted cached tiles; the worker owns scientific calculations and manifests. Browsing can use approved overviews or provider thumbnails. Remote dynamic COG access is an option later, but only with connection-time egress controls and measured load behavior.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#security)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R05: TiTiler COG endpoints](https://developmentseed.org/titiler/endpoints/cog/)
- [R06: GDAL virtual file systems](https://gdal.org/en/stable/user/virtual_file_systems.html)
- [R07: OWASP SSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

# A11 uploads

**Status:** Proposed (D-S1-4, 2026-12-08). Upload limits and media lanes need capacity and safety tests. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

arbitrary binary AV pipeline vs links and constrained media

## Proposed decision and rationale

I would not build a general-purpose file hosting platform. P0 accepts re-encoded PNG/JPEG only (10 MiB, 20 MP, output edge at most 4096); no SVG, archives or video. Research artifacts can point to versioned external references. Short audio (20 MiB, 120 s) is conditional on isolated processing and capacity/safety tests. Re-encoding reduces risk but is not a proof that a file is safe.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#security)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R17: OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.

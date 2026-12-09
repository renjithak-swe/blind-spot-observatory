# M08-M12 participation report

Date: 2026-12-09. Branch `100x/bso-product-design`, local commits only (nothing pushed, published or deployed). Approval: `M08_M12_BATCH_APPROVAL.md`. Rules: G17 vertical slices, G18 mockups as contracts, G19 continuous execution.

## What exists now (each item has backend, UI and tests in the same slice)

| Module | Screens | Backend (migration) | Web route | Tests |
|---|---|---|---|---|
| Phase A restore | 01, 02, 03, 03a, 04, 05, 11 | 0029-0030 | `/`, `/map`, `/explore/*`, `/investigations/:id/*` | see PROJECT_STATE |
| M08 drafts, consent, images | (infrastructure UI; no mockup) | 0031 drafts, 0032 assets | `/investigations/:id/drafts[/:cid]` | `test_m08_drafts`, `test_m08_media`, `drafts.spec.ts` |
| M09 review, dialogue, governance | 14, 14M, 14R, 14W | 0033 dialogue; reviewer assignment endpoints | `/review`, `/review/queue`, `/review/governance`, `/review/contributions/:cid` | `test_m09_dialogue`, `review-governance.spec.ts` |
| M10 pathways | 06, 07, 08, 09, 10 | content validation (no migration) | `/perspectives`, `/perspectives/:slug[/:cid]` | `test_m10_pathways`, `pathways.spec.ts` |
| M11 proposals | 12, 12A, 12B, 12C | 0034 participants and discussion | `/proposals`, `/proposals/new`, `/proposals/:id` | `test_m11_collab`, `proposals.spec.ts` |
| M12 constellation | 13 | 0035 explicit relations | `/investigations/:id/perspectives` | `test_m12_constellation`, `constellation.spec.ts` |

Latest verified results (real exit codes): `make test` API 493 passed, worker 96 passed; `npx playwright test --workers=2` 78 passed (fixture/mocked API); `npm run typecheck` and `npm run build` exit 0; `make check-assets` exit 0; `make lint` reports only two findings that predate this batch (`catalogue/providers.py` B904, `worker/ndvi.py` SIM108).

## What the scientific and ethical invariants look like in the product

- Non-detection is not absence: ecological states are OBSERVED, NOT_DETECTED ("surveyed, no evidence found"), NOT_SURVEYED, UNKNOWN (the default). Unknown fields stay blank, never zero.
- Epistemic class and review state are separate facts everywhere (Screens 13, 14); a reply in the dialogue never changes review state.
- Consent is explicit and deny-by-default; nothing is pre-selected; PUBLIC is blocked; the audiences a contributor allows are what a reviewer can see; a withdrawal request denies reviewers at once.
- The constellation draws a line only where a person stated a relationship; nothing is inferred or scored.
- Policies that do not exist (stewardship group, appeals, community influence, policy changelog) are marked "not yet established", not invented.
- Images are re-encoded, EXIF/GPS stripped, original not kept; delivered only through an authorised owner endpoint.

## Deviations from the original mockups (G18; all stated in the UI)

Not built, and shown as "not yet available" where the mockup has the control: voice notes, map marking, pixel inspector, analysis workspace and notebook attachments (08), audio/video/large uploads and remix/CC licences (09), habitat map, ecological relationship diagram and seasonal calendar (10), Spatial View (13), appeals and the governance policies (14), inviting specific collaborators (12), Public visibility (07, 09). The 12 hero shows a generic "connected blind spot" card instead of invented Agara Lake text. Screen titles say "the place" where the mockup names Agara Lake. Mockup category chips on 12 use a closed theme list.

## Not verified, not done, or risky

- **Real-stack check of M08-M12 is pending.** The live API image rebuild (about 40 min on this link) was still running; M09-M12 migrations 0033-0035 are applied only on the disposable test DB. The Phase A and M08-S1 real-stack screenshots exist (`docs/product/fidelity/phaseA/`); M08-M12 have fixture-based e2e only, so a mocked contract could differ from the live API.
- No before/after fidelity screenshots yet for Screens 06-14.
- Reviewer appointment, consent wording, review criteria, community rules and ethics approval are provisional or absent: they need real authority (G19) and are not simulated.
- Drafts keep image bytes in Postgres (`shortcut`: move to private object storage if volume grows). No virus scanning; the sanitiser decodes and re-encodes in a limited child process.
- A reviewer can record outcomes through the older review form; the review-checks list shows only facts the system holds (consent recorded, reviews recorded), not scientific suitability.
- Browser accessibility was checked by role and label queries in e2e, not with an assistive-technology pass or axe.
- No M13+ work, no real participant data, no push or deployment.

# Screen navigation contract (G18, D-B-1)

Source of truth for routes, entries, exits and context. Mockups: `docs/product/original-mockups/`. Prototype views: `BSO_Fellowship_Interactive.html` (`views['NN']`). Component detail: `COMPONENT_TRACEABILITY.csv`. **Status** here means navigation reachability; fidelity and verification status live in the traceability CSVs and `M08_M12_PARTICIPATION_REPORT.md`.

## Global rules
- **Context carriers.** Guest place/AOI/compared observations: in-memory `placeSelection` (lost on reload; T31, no geometry in any URL). Saved work: opaque investigation id in the path, authorised server-side (404 for outsiders). Question being written: in-memory `questionDraft`. Guest → signed-in: the existing 15-minute server-side handoff draft + HttpOnly cookie.
- **Never** put private geometry, contribution text, tokens or session data in a URL. Query parameters hold only whitelisted, shape-checked values (`?property=<registry key>`, `?tab=<known tab>`).
- **No side effects by navigating.** Arriving at a screen never creates an investigation, registers evidence, starts a job or submits a contribution. Persistent actions are explicit buttons; when login is required the screen says why and offers the handoff.
- **Back/forward:** all screens are client routes; browser back returns to the previous screen. **Refresh:** saved-investigation routes restore from the server; guest routes lose the in-memory selection and show an explicit "choose a place" state with a link to `/map`. **Deep link:** an unknown or unauthorised investigation id shows the API error (404/403), not data.
- **Unavailable pathways** (screens not built yet) are shown as disabled with the reason, never as dead links.

## Left rail (D-NAV-1)
Explore → 02 `/map` · Investigate → 04 `/explore/blind-spots` · Contribute → 06 `/perspectives` · Stewardship → 14 `/review/governance` · Learn → 16 `/atlas`. One list (`shared/components/rail.tsx`). Investigate screens also link to `/investigations` ("Saved investigations").

## Main experiences
| ID | Mockup / prototype | Route | Parent | Entry points | Exit points | Guest | Signed-in | Empty / unavailable | Built |
|---|---|---|---|---|---|---|---|---|---|
| 01 Welcome | prototype `01` (no jpg) | `/` | — | direct | 02 (search / Explore a place); How BSO works (01-04, not built); unanswered questions (01-03, M14) | full | same | no invented questions | yes (entries, How BSO works, credits) |
| 02 Map & area | `02-map.jpg` | `/map` | 01 | 01, rail Explore, 03 back | 03 (Explore this area) | full (rectangle, coordinates, period) | same | unsupported sources shown as not connected | yes |
| 03 Place Observatory | `03-observatory.jpg` | `/explore/place` | 02 | 02, 04/05/11 links | 03a (two ticked acquisitions), 04, 05, 11, save | discovery, passport, no save | save as investigation | discovery failed ≠ none; capped | yes |
| 03a Comparison Studio | `03a-comparison.jpg` | `/explore/compare` (guest, in-memory pair); analytics in investigation Map tab until merged | 03 | 03 | 03, 04 | read-only A/B, quantitative disabled with reason | analytics via saved investigation (gap: not yet in this screen) | no pair → explanation + link | yes (Phase A) |
| 04 Blind Spot Explorer | `04-blindspot.jpg`, prototype `04` | `/explore/blind-spots` (guest) · `/investigations/:id/blind-spots` | 03 / investigation | 03 next steps, 03a, 05 ("Inspect the blind spots"), Place save result, old tab (redirect) | 05 (Many ways of knowing; "Investigate" on a missing item), Propose an observation (12: via investigation Observe-next tab until M11), back | place chip, general "why", Missing Map **unavailable** until the area is saved (handoff offered) | Missing Map, Observation gaps, Uncertainty, coverage-at-a-glance from the real assessment | no assessment → "unavailable", never 0 | yes (Phase A) |
| 05 Many Ways of Knowing | `05-redesign-storyboard.jpg`, prototype `05` | `/explore/ways-of-knowing` · `/investigations/:id/ways-of-knowing` (`?property=`) | 04 / investigation | 04, 03, 11, investigation tabs | 11 (Refine / Ask), 04, 03 (remote sensing pathway), contribute (interim: investigation Interpretations tab; 06 in M10), pathways 08/10/07/09 disabled until M10 | public registry projection, no existing-evidence | evidence count + assessment count used | unresolved list explains | yes (Phase A) |
| 06 Perspectives Gateway | `06-gateway.jpg` | `/perspectives` (M10) | 05 / 11 | 05, 11 | 07–10 | — | — | — | yes (M10) |
| 07 Field Notebook | `07-citizen.jpg` | `/perspectives/field-notebook` (M10) | 06 | 06, 05 | 14 | — | — | — | yes (M10) |
| 08 Evidence & Research Studio | `08-scientist.jpg` | `/perspectives/research-studio` (M10) | 06 | 06, 05 | 14 | — | — | — | yes (M10, map parts stated unavailable) |
| 09 Beyond the Visible | `09-artist.jpg` | `/perspectives/beyond-the-visible` (M10) | 06 | 06, 05 | 14 | — | — | — | yes (M10) |
| 10 Living Systems Explorer | `10-ecologist.jpg` | `/perspectives/living-systems` (M10) | 06 | 06, 05 | 14 | — | — | — | yes (M10, map/diagrams stated unavailable) |
| 11 Question Lab | `11-explorer.jpg`, prototype `11` | `/explore/question-lab` · `/investigations/:id/question-lab` | 05 (and 06 later) | 05, 03, 04 | 05, 03, save → 05, perspectives (disabled until M10) | write in memory; save needs a saved area | save as a new question version | AI help deferred (M15) | yes (Phase A) |
| 12 Observe Differently (+12A design, 12B workspace, 12C browse) | `12-proposals.jpg` | `/proposals`, `/proposals/new`, `/proposals/:id` (M11) | 04 / 05 | 04, 05, 11 | 13 | — | — | — | yes (M11) |
| 13 Collective Perspectives | `13-collective.jpg` | `/investigations/:id/perspectives` (M12) | investigation | 05, 14 | source screens | — | — | — | yes (M12) |
| 14 Review, Dialogue & Governance (+14M, 14R, 14W) | `14-governance.jpg` | `/review/...` (M09) | — | contribution status, steward queue | 13 | — | — | — | yes (M09) |
| 15 Living Investigation | `15-investigation.jpg` | `/investigations/:id` | 03 / 04 | list, save | all above | — | owner/members | — | yes (tabs; not the mock composition) |
| 16 Unanswered Atlas | `16-atlas.jpg` | `/atlas` | 01 | rail Learn | 02 (search a place), How BSO works | layout and world map | same | nothing published: no pins, counts or example inquiries (publication is M13/M14) | shell only (D-NAV-1) |

## Actionable components (Screens 04, 05, 11)
| Screen | Component | Destination or action |
|---|---|---|
| 04 | Coverage / Uncertainty / Observation gaps tabs | switch view in place (no navigation) |
| 04 | Assess a scene (Missing Map) | queue `missingness` job (signed-in, explicit) |
| 04 | "Show in …" under Why | switch view |
| 04 | What might be missing → Investigate | 05 with `?property=` |
| 04 | How could we observe better → checkboxes | local selection only (feeds no record yet) |
| 04 | Propose an observation | investigation Observe-next tab (12 later); disabled note for guests |
| 04 | Many ways of knowing → | 05 |
| 05 | Property chips (optional, skippable) | `?property=` (replace history entry) |
| 05 | Pathway card: Methods | expand in place |
| 05 | Pathway card: Explore pathway | remote sensing → 03; others disabled until M10 |
| 05 | Refine / Ask a question | 11 |
| 05 | Contribute a perspective | interim: investigation Interpretations tab (06 in M10) |
| 11 | Textarea, details, missing-evidence chips, Add your own | `questionDraft` in memory |
| 11 | Save question | `POST /investigations/:id/questions` (new version; no property required; works for a first question) |
| 11 | Explore all evidence | 03 |
| 11 | Invite different perspectives | disabled until M10 (reason shown) |

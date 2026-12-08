# Product component specification — v2.1 (original visual baseline)

## Navigation and product decisions
The six workspaces share a single place/question context: Discover (01,02,16), Observe (03,03A,04), Question (05,11,13), Contribute (06–11 plus P), Collaborate (12,12A/B/C), Steward (14,14M/R/W,15). L is a shared login handoff, P a shared disclosure preview; neither is an independent app. 17 main experiences plus eight child/utility views. A citizen can use the scientist pathway; identity never determines epistemic class. Guest can read only eligible public records and preview permitted assets; authentication at save/submit/compute/join. The prototype uses illustrative data.

![Product navigation](diagrams/journey.svg)

### Shared controls (apply to every view)
| ID | Component | Implementation / state | API/module | Test |
|---|---|---|---|---|
| G01 | Navigation rail / Explore, Investigate, Contribute, Steward, Learn | Route groups, not permissions; route guard, preserve question/AOI in session; guest public views | local, IV2/GV1 | Deep link and back work; no private read by changing route |
| G02 | Back / breadcrumbs | History with known internal fallback, context store keyed by opaque ID; no exact geometry in URLs | local, ES1 | No stale AOI, no unsafe return_to |
| G03 | Persistent fixture notice and scope | data_mode, selected place, source/method scope; prototype constant synthetic; real API from authorized context | IV2 | Fixture never mixes with live; no fabricated availability |
| G04 | Account / save / sign-out | OIDC BFF, capabilities from session; own drafts/review assignments only; clear transient state on signout | ME1/ES2/ES3 | Guest read without login, role not privilege |
| G05 | Loading/empty/error/stale | TanStack Query key includes context revision; skeleton + aria-live, retry, cancel stale request, typed error not zero; no infinite loading | all APIs | Failed/truncated/unsupported/unknown not conflated |
| G06 | Accessibility and responsive shell | Native controls, labels/focus, keyboard map alternatives, list/table, no color-only states, reduce motion; privacy warning | local + same validator | WCAG target, manual AT tests before claim |
| G07 | Local form controls | Validate typed fields and preserve in-memory unsaved edits; live draft revision optimistic CAS and explicit submission | DR2/DR3 | Reload behavior stated; conflict does not overwrite |
| G08 | Prototype-only navigation | Clickable HTML demo, sample state and reset; never calls live services | none | No real login/uploads/AI/processing; explicit fixture label |

## Per-screen control inventory
Baseline component contracts from v2 are identified below. The original-screen feature matrix supplements them and takes precedence on visual layout, retained controls, and planned capability scope. Pure decoration has no API or data meaning. Technology alternatives and reasons are ADR A01–A15 in ARCHITECTURE.md; API operation IDs resolve in API_CONTRACTS.md. Each row covers UI behavior, responsible module, collation/storage and failure/acceptance. Do not remove original controls because a capability is staged. Preserve placement and meaning; show available, not configured, requires login/refinement, unassessed or planned status. Correct unsafe or misleading labels in live data only. See ORIGINAL_FEATURE_TRACEABILITY.csv for retained original controls.

## Screen 01 — Welcome
*The Earth is observed in many ways. But never completely.*

**User job:** Find a place without knowing GIS or creating an account.

**Entry/exit:** Back to start; actions in the table define forward routes. All shared controls G01–G08 apply.

Original landing image is unavailable. Preserve the previously approved tagline, hero/search intent and dark atlas design; the v2 landing is a supplemental navigation reference only, not a replacement visual.

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 01-01 · Place search | Search for a lake, city, river or forest. → 02 | GE1 · catalogue · A04 | Query in transient memory; server broker returns labelled provider candidates; no persistent investigation. | Explicit submit, no autocomplete on public Nominatim; error offers manual AOI. |
| 01-02 · Explore a place | Open the place and area selection workspace. → 02 | local · web · A01 | Carry query in memory; no geometry in URL. | Guest can enter without login; reset clears query. |
| 01-03 · Explore unanswered questions | Start with an existing public inquiry instead of a place. → 16 | AT1 · atlas · A03,A10 | Published generalized inquiry projection, cursor. | No live pins if no records; fixture labels persistent. |
| 01-04 · How BSO works | Learn about knowledge types and stewardship before participating. → 14 | GV1 · governance · A10 | Public policy/method versions, no private submissions. | Policy page public; planned governance explicitly labelled. |

## Screen 02 — Choose a place
*Where would you like to explore?*

**User job:** Locate a place and choose whether to browse a large area or refine it for analysis.

**Entry/exit:** Back to 01; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 02](original-mockups/02-map.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 02-01 · Search place | Enter a place name and submit; choose a returned boundary. → 02 | GE1 · catalogue · A04 | Broker cache query/locale and normalized results with source/attribution; selection in memory. | Timeout/no results distinct; manual coordinate fallback. |
| 02-02 · Boundary selection | City boundary (illustrative 741 km²); small lake AOI (illustrative 2 km²). | AO1 · investigations · A08 | Canonical GeoJSON via server validation, geodesic area, bbox span and revision. | City discovery allowed but analysis disabled; no automatic clipping. |
| 02-03 · Map and area editor | Illustrative basemap; choose preset boundary or use coordinates below. | AO1 · exploration · A01,A08 | MapLibre display; local geometry draft; PostGIS canonical validation. | Map failure leaves accessible coordinates; fixture map is not a measured boundary. |
| 02-04 · Coordinate or radius editor | Alternative to drawing: north/south/east/west bounds or center and radius. | AO1 · exploration · A08 | Generate canonical polygon; enforce CRS, vertex count, topology and span. | All actions keyboard accessible; invalid coordinates inline; no silent repair. |
| 02-05 · Observation time window | Choose start and end of inquiry. | ES1,OB1 · exploration/catalogue | UTC interval stored in memory/session only; query key includes time. | Reject end before start and intervals >365 days guest. |
| 02-06 · Area eligibility | Discovery allowed for city; quantitative analysis requires <=25 km² and sign-in. | AO1,JB0 · processing admission · A07 | Server calculated area and grid budget, policy version; no scene fetch on rejected request. | Show explicit reason and refine action, not misleading scene count. |
| 02-07 · Explore catalogue | Browse available observation records; does not start a processing job. → 03 | OB1 · catalogue · A05 | Primary provider, source_query_execution; page/cursor and candidate handles. | Show partial/truncated/failed separately; no false absence. |
| 02-08 · Refine to small area | Choose the lake preset or manually narrow the area. → 02 | AO1 · exploration | Update local AOI revision, invalidate selected candidates. | No auto computation; context restored when returning. |

## Screen 03 — Place Observatory
*What has been observed?*

**User job:** Inspect source records and their scope before interpreting or comparing.

**Entry/exit:** Back to 02; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 03](original-mockups/03-observatory.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 03-01 · Observation source | Sentinel-2 optical (primary); other sources not configured. | OB1 · catalogue · A05 | Configured source registry and source query status; no P0 provider fan-out. | Radar/weather shown as not configured, not no observations. |
| 03-02 · Observation ribbon | Select dated acquisition records, not an inferred continuous time series. | OB4 · catalogue | Collate run candidate acquisition identity, timestamps, truncation, quality unknown. | Dates keyboard selectable and table equivalent; failed query unknown. |
| 03-03 · Selected observation | Preview only, with acquisition identity and render legend. | OB3 · tiles/evidence · A06 | Approved thumbnail or internal staged raster handle; cache immutable public EO tiles only. | Unavailable preview leaves metadata; no remote URL parameters. |
| 03-04 · Sensor Passport | Native band resolution, measurement, processing level, source, calibration and metadata status. | OB2,EV2 · evidence · A05 | STAC snapshot fields typed reported/derived/unknown; no fabricated missing metadata. | Scene cloud cover clearly not AOI coverage. |
| 03-05 · Available vs unknown | Returned records, query completeness, not-configured sources and as-of. | OB1,OB4 · catalogue | Provider query execution counts and exact retrieval scope; no global completeness claim. | Show retry/stale states; no-match only within successful query. |
| 03-06 · Compare observations | Select two eligible candidates for visual comparison. → 03A | CP0 · comparison | Keep candidate handles in exploration state; server checks visibility and purpose. | Fewer than two: disable compare with reason in live UI. |
| 03-07 · Inspect limitations | Open observation audit with selected evidence or unassessed state. → 04 | BL2 · limitations | Retrieve eligible existing assessments; no new guest compute. | Unknown is visible; login required to compute new assessment. |
| 03-08 · Save investigation | Sign in to save exact AOI and register selected evidence. → L | ES1,IV1,EV1 · identity/investigations/evidence · A09 | Explicit handoff, then atomic save with owner and evidence snapshots. | Cancellation leaves guest state; never auto-save on login. |

## Screen 03A — Comparison Studio
*Do these observations tell the same story?*

**User job:** Compare visual representations; request numerical difference only when scientific compatibility is established.

**Entry/exit:** Back to 03; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 03A](original-mockups/03a-comparison.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 03A-01 · Observation A / B | Select two dated records; same place does not imply same measurement. | OB1,CP0 · catalogue/comparison | Candidate/evidence versions and scope; preserve different product identities. | No comparison until two eligible inputs; expiry prompts reselect. |
| 03A-02 · Side-by-side viewers | Independent legends and synchronized extent; illustrative optical panels. | OB3 · tiles · A06 | Render handles, style and zoom independent from analytical grid. | Keyboard select/link pan alternate, failed tile does not become no-data metric. |
| 03A-03 · Comparison purpose | Visual exploration or paired NDVI difference. | CP0 · comparison · A08 | Purpose-specific method policy; no client supplied suitability. | Unsupported purpose shows reason, not generic score. |
| 03A-04 · Compatibility assessment | Measurement, calibration, geometry, temporal and QA prerequisites. | CP0 · comparison | Server decision with reason codes, profile version; candidate mode preliminary. | Unknown critical metadata blocks numeric result; visual allowed if meaningful. |
| 03A-05 · Estimate analysis | Guest cannot queue new compute; contributor needs <=25 km² and <=250k cells. | JB0 · processing · A07 | Estimate grid and bytes before admission, no persistence except bounded request logs. | Large city, wrong grid or over-budget returns reason. |
| 03A-06 · Request bounded analysis | Authenticate, then explicitly confirm job; fixture simulates sign-in only. → L | JB0,JB1,JB2 · processing | Quota reservation, experiment, job and fenced manifest; poll status. | Never start job for guest; cancellation/retry bounded, processing != suitability. |
| 03A-07 · Results and common coverage | No computed result in mockup. Real output only from validated manifest. | JB2 · processing/provenance | Pairwise common mask, weighted stats and evidence versions; immutable result. | Failed/unknown shows no number; no demo stats in live mode. |
| 03A-08 · Audit blind spots | Carry selection and assessment to the limitation audit. → 04 | BL2 · limitations | Context IDs and evidence links; explicit unknown state. | Does not require successful numeric comparison. |

## Screen 04 — Blind Spot Explorer
*What are we not seeing?*

**User job:** Inspect detected or documented limitations, including unknowns; choose a gap to investigate.

**Entry/exit:** Back to 03A; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 04](original-mockups/04-blindspot.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 04-01 · Assessment scope | Selected AOI, time, method, exact observation references and assessment status. | BL2,JB2 · limitations/provenance | Run scope and policy version; unknown if no assessment. | No scene-level cloud substituted for AOI QA. |
| 04-02 · Missing Map | Illustrative coverage legend: outside footprint, nodata, obscured, invalid QA, valid, unknown. | BL2,OB3 · limitations/tiles · A08 | Versioned categorical mask and equal-area weighted area; display only if valid run. | Map alternative is table, no invented percentages. |
| 04-03 · Coverage and quality | Assess geometric intersection and usable pixels, not identical concepts. | BL1,BL2 · limitations worker | Per-class area and denominator, method and mask asset refs. | Absent mask = unknown; area closure gate. |
| 04-04 · Temporal gaps | Assess gaps in retrieved usable observations for a stated question. | OB4,BL2 · limitations/catalogue | Query completeness, timestamps and cadence requirement. | Failed/truncated query cannot prove absence. |
| 04-05 · Resolution and measurement | Native/effective scale and known detection or measurement limitations. | EV2,BL2,CT1 · evidence/capability | Expert-approved capability rules, evidence passport; no detection probability. | No blanket claim subpixel objects invisible. |
| 04-06 · Knowledge gaps | Select a question current evidence cannot independently establish. | BL2,Q2 · limitations/questions | Attributed rules/human assertions; show origin/review and scope. | Not every knowledge gap is raster-detectable. |
| 04-07 · Run assessment | Save and request bounded assessment only after sign-in. → L | BL1,JB0 · limitations/processing | Assessment job inputs exact AOI/evidence; immutable output. | Guest sees existing permitted records or unassessed. |
| 04-08 · Investigate water quality | Carry the illustrative water quality question forward. → 05 | Q1,Q2,CT1 · questions/capability | Question original text, accepted requirement, limitation ref; guest transient until saved. | Question may remain open; never declare contamination. |
| 04-09 · Report another blind spot | Contribute a limitation not represented by current rules. → 06 | BL3,DR1 · contributions/limitations | Draft with origin, rationale, optional references. | No AI-generated truth claim, role not gate. |

## Screen 05 — Many Ways of Knowing
*How else could we understand this place?*

**User job:** Explore a question through complementary knowledge rather than another generic layers panel.

**Entry/exit:** Back to 04; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 05](original-mockups/05-redesign-storyboard.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 05-01 · Investigation question | Can available observations establish the lake’s water quality? | Q2,CT1 · questions | Question version + origin limitation; original preserved. | Edit creates revision; unresolved is allowed. |
| 05-02 · Remote sensing | Potential surface-characteristic evidence; not a microbiological test. | CT1 · capability/catalogue | Rule match, visible retrieved source refs or potential method only. | Show available/not configured/unknown separately. |
| 05-03 · Field measurements | Dissolved oxygen, pH or microbiological sampling where appropriate. | CT1 · capability | Expert-reviewed observable-method match, actual dataset refs only if retrieved. | No field samples claimed in fixture. |
| 05-04 · Ecological knowledge | Survey species, habitats and effort with distinct non-detection semantics. | CT1 · capability/ecology | Potential method and relevant authorized contributions. | No inference of biodiversity from NDVI alone. |
| 05-05 · Situated knowledge | First-person observations and local histories, with attribution and context. | CT1 · capability/contributions | Visible typed contribution records; no private search counts. | Lived account not converted to water quality measurement. |
| 05-06 · Creative inquiry | Sound, memory and alternative representation. | CT1 · capability/contributions | Potential method and artwork context, rights/visibility. | No automatic scientific class assignment. |
| 05-07 · Environmental context | Weather or hydrology products only if configured and relevant. | CT1 · capability/catalogue | Source semantic type (model/reanalysis/measurement) and availability state. | No unconfigured data described as measured. |
| 05-08 · Bring a perspective | Choose how to contribute to the question. → 06 | local · web/contributions | Carry question and origin limitation in memory. | No identity hierarchy or login before choosing. |
| 05-09 · Explore observation ideas | See proposals before starting your own. → 12 | PR1 · proposals | Visible question-linked proposal summaries, match reason and participation stage. | Browse not membership; no fabricated active projects. |

## Screen 06 — Perspectives Gateway
*How do you see this place?*

**User job:** Choose an intent or contribution path; a profile is optional and never an access role.

**Entry/exit:** Back to 05; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 06](original-mockups/06-gateway.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 06-01 · Share an everyday observation | Citizen or community observer: record what you noticed. → 07 | DR0 · contributions | Set pathway=community, question context; no persistent draft yet for guest. | Plain language and optional photo; no required profession. |
| 06-02 · Examine the evidence | Scientist or researcher: challenge a method or add evidence. → 08 | DR0 · contributions/annotations | Pathway=scientific, exact evidence version selection. | Anyone may use; reviewer role not granted. |
| 06-03 · Offer another representation | Artist or creative researcher: explore sensory or cultural dimensions. → 09 | DR0 · contributions | Pathway=creative, intended meaning and rights context. | No demand for scientific validation of creative work. |
| 06-04 · Document living systems | Ecologist or field observer: record survey, species or habitat. → 10 | DR0 · contributions/ecology | Pathway=ecological, observation/survey distinction. | Not detected requires protocol, not identity credential. |
| 06-05 · Ask a question | Curious explorer: contribute an unanswered question. → 11 | DR0 · questions/contributions | Pathway=question, original text. | No required answer or AI. |
| 06-06 · Not sure / something to share | Start with simple account and choose type later. → 07 | DR0 · contributions | Manual type selection in shared draft schema. | Switch without deleting original; ask explicit confirmation for incompatible fields. |

## Screen 07 — The Field Notebook
*What have you noticed?*

**User job:** Record an everyday account without translating it into an unsupported scientific claim.

**Entry/exit:** Back to 06; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 07](original-mockups/07-citizen.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 07-01 · Observation account | Tell us in your own words. | DR3 · contributions · A02 | Original text immutable on submit, typed community revision; guest in-memory only. | Blank blocks submit, approximate observation accepted. |
| 07-02 · When did you notice? | Approximate period, single/repeated event, or unknown. | DR3 · contributions | Observation time separate from submitted_at, precision and repetition fields. | Unknown not forced to today. |
| 07-03 · Where did you notice? | General area or optional marker; exact location not required. | AN1,DR3 · annotations/privacy | Private geometry with precision choice, never URL. | Shared computer/sensitive mode; general area valid. |
| 07-04 · Firsthand or reported? | Firsthand, heard from another person, or unsure. | DR3 · contributions | Source context field; avoid naming others without permission. | Preserve contributor’s phrasing, no trust score. |
| 07-05 · Add a photo | P0 JPEG/PNG <=10 MiB; voice note planned only after P1 safety checks. | UP1,UP2 · assets · A11 | Quarantine then sanitized derivative and metadata; no actual upload in prototype. | Reject malformed/oversize/EXIF leak; photo optional. |
| 07-06 · Optional guided questions | Use structured prompts; AI enhancement optional. | AI1 · AI · A12 | Manual questionnaire default; consent-scoped suggestion refs if enabled. | Offline AI does not interrupt form; no invented diagnosis. |
| 07-07 · Privacy and consent | Private draft, review only, investigation members, or public after review. | CN1 · consent · A10 | Audience, purpose, attribution, precision, reuse, AI flags separate. | Default private; preview before submit. |
| 07-08 · Review contribution | See the exact proposed disclosure and submit after sign-in. → P | SB1,CN1 · contributions/reviews | Expected revision + consent version + preview digest; immutable submitted record. | No real submission in demo; guest login handoff explicit. |

## Screen 08 — Evidence & Research Studio
*Examine the evidence. Question the method.*

**User job:** Create an evidence-linked scientific annotation or independent analysis with reproducibility context.

**Entry/exit:** Back to 06; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 08](original-mockups/08-scientist.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 08-01 · Target evidence | Select exact observation or derived product version; independent measurement can reference own source. | EV2,DR3 · evidence/contributions | Version ID, source snapshot, manifest and passport. | Cannot cite unknown version as verified; independent context allowed. |
| 08-02 · Spatial annotation | Select shoreline region or define coordinates; avoid precise sensitive disclosure. | AN1,AO1 · annotations · A08 | Geometry and evidence version linked; private scope, optional geometry. | Keyboard coordinate alternative; no arbitrary raster processing. |
| 08-03 · Contribution type | Methodological limitation, interpretation challenge, independent measurement, reproducible analysis. | DR0,DR3 · contributions | Discriminated science schema; epistemic class explicit per assertion. | No authority granted from selected type. |
| 08-04 · Finding and method | Describe observation, processing choices, assumptions and limitations. | DR3 · contributions | Original + methodology + rationale; revision with source refs. | No causal auto conclusion, unknown parameters noted. |
| 08-05 · Supporting research links | Versioned GitHub commit/Zenodo DOI or other immutable reference, optional SHA-256. | AR1 · assets · A11 | External URL, version, checksum status, license, disclosure review; no server fetch by default. | No hosted .py/.ipynb or multi-GB rasters; unverified link labelled. |
| 08-06 · Analysis and suitability | Inspect manifest/compatibility; return to comparison for bounded numerical jobs. | CP0,JB2 · comparison/processing | Verified job results only; no notebook execution. | Incompatible/unknown prevents quantitative claim publication. |
| 08-07 · Consent and attribution | Choose audience and reuse separately; precise site may be sensitive. | CN1 · consent | Current consent revision and public projection preview. | No public default; review exact revision. |
| 08-08 · Review contribution | Preview the scientific annotation and supporting references. → P | SB1,CN1 · contributions/reviews | Submit version and review assignment after auth. | No automatic acceptance; draft retained on conflict. |

## Screen 09 — Beyond the Visible
*How else could this place be experienced?*

**User job:** Contribute creative inquiry without reducing art to data decoration.

**Entry/exit:** Back to 06; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 09](original-mockups/09-artist.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 09-01 · Creative canvas | Illustrative lake artwork; preview representation and its intended context. | DR2,UP2 · contributions/assets | Sanitized image derivative, alt text and rights; demo artwork not actual participant work. | Media unavailable leaves text and attribution. |
| 09-02 · Medium of inquiry | Visual art, sound/listening, photography, story/memory, performance or experimental sensing. | DR3 · contributions | Medium enum and optional narrative; no universal file requirement. | P0 audio/video via external links, not direct uploads. |
| 09-03 · Artist statement | What does the work make visible or question? | DR3 · contributions | Original statement, question links, intended interpretation. | Creative work not automatically empirical or speculative. |
| 09-04 · Attach work | JPEG/PNG <=10 MiB; external versioned audio/video/work reference. | UP1,UP2,AR1 · assets · A11 | Sanitized media and artifact references; no 2 GB promise. | Optional, restricted rights or size errors; manual text available. |
| 09-05 · Spatial and sensory context | Optional general location, date, description and alt text/transcript. | AN1,DR3 · annotations/contributions | Generalized geometry and accessible representation fields. | No precise recorded location in public metadata by default. |
| 09-06 · Rights, attribution and consent | Choose private/review/member/public; reuse/derivative/AI are independent choices. | CN1 · consent | Rights holder declaration, consent revision and license metadata. | No forced Creative Commons license, no implied remix rights. |
| 09-07 · Review contribution | Preview the creative inquiry and its intended audience. → P | SB1,CN1 · contributions/reviews | Review rights/context, not aesthetic merit or scientific truth. | Explicit submission after auth, no automatic publication. |

## Screen 10 — Living Systems Explorer
*What lives here, and what might we be overlooking?*

**User job:** Document ecological relationships and survey limits without treating non-detection as absence.

**Entry/exit:** Back to 06; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 10](original-mockups/10-ecologist.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 10-01 · Habitat / survey scope | Illustrative habitat view; select general area or enter coordinates. | AO1,AN1 · annotations/ecology | Survey geometry private; public generalization only with approval. | No inferred actual habitat polygon in mockup. |
| 10-02 · Record type | Species occurrence, habitat condition, interaction, survey gap. | DR3,EC1 · contributions/ecology | Typed observation/sampling-event schema; taxonomy uncertainty retained. | No required species guess. |
| 10-03 · Observation state | Observed, not detected, not surveyed, unknown. | EC1 · ecology | State plus sampling event target/protocol/effort; no default absence. | Not detected requires valid survey and target; not surveyed != zero. |
| 10-04 · Survey effort | Method, duration, observers, time and conditions; unknown where allowed. | EC1 · ecology | Sampling event linked occurrence records; units and effort. | Validate positive duration and required non-detection context. |
| 10-05 · Observation notes | Describe organism, habitat or relationship, identification uncertainty. | DR3,EC1 · contributions/ecology | Original notes, taxon identifier if known, confidence as context not score. | Unknown ID valid; no automatic species certification. |
| 10-06 · Sensitive location | Hide location, approved general area, or review-only precise location. | CN1 · privacy · A10 | Sensitivity and audience-specific projection; exclude private counts. | No universal 500 m fuzz guarantee; fail closed. |
| 10-07 · Supporting material | Optional photo or external survey protocol; P0 image limit applies. | UP1,UP2,AR1 · assets | Sanitized derivative, rights, protocol refs. | No raw EXIF coordinates in public preview. |
| 10-08 · Review ecological record | Review protocol, uncertainty and consent before submission. → P | SB1,CN1 · contributions/reviews | Exact submitted revision and scoped review assignment. | No survey claim without context; not a biodiversity census. |

## Screen 11 — The Question Lab
*What makes you curious?*

**User job:** Preserve an open question and discover evidence pathways without forcing an answer.

**Entry/exit:** Back to 06; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 11](original-mockups/11-explorer.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 11-01 · Your question | Why do observations of this lake look different? | Q1,DR3 · questions | Original text, scope and optional source refs, no mandatory answer. | Question without evidence valid; sensitive details review. |
| 11-02 · Related questions | Search visible inquiries; similar is not duplicate. | Q3 · questions · A03 | Full-text search of authorized projection, match explanation. | No fabricated similar records or private counts. |
| 11-03 · Existing evidence | Relevant visible observations and limits if available. | CT1 · capability | Rule-matched evidence vs potential method with source status. | No source match = open, not invented data. |
| 11-04 · Possible investigation paths | Compare time periods, seek field measures, invite perspectives. | CT1 · capability | Versioned deterministic rules; user selects requirements. | No unsupported causal answer. |
| 11-05 · Optional help | Generate a suggested question or follow-up, never an automatic conclusion. | AI1 · AI | Consent and retrieval snapshot; approved edits only. | Model disabled: same form and deterministic options. |
| 11-06 · Save open question | Preview question and choose visibility before submitting. → P | Q1,CN1,SB1 · questions/contributions | Question contribution revision; public only after eligible review. | No auto-follow or invitation; login required to persist. |
| 11-07 · Explore alternative methods | Browse potential proposals for this question. → 12 | PR1 · proposals | Question-linked permitted proposals; empty explicit. | No membership implied by navigation. |

## Screen 12 — Alternative Observation Studio
*What should we observe differently?*

**User job:** Discover existing proposals first; decide whether to browse, offer help or start a distinct idea.

**Entry/exit:** Back to 05; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 12](original-mockups/12-proposals.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 12-01 · Connected question and blind spot | Current observations do not establish all dimensions of water quality or sensory experience. | Q2,BL2 · questions/limitations | Exact origin version and scope; context links. | If no origin, choose question or enter one. |
| 12-02 · Explore existing ideas | Read methods, stage and what help is needed; no commitment. → 12C | PR1,PR3 · proposals | Visible question-linked summaries and member needs; cursor. | No join from browsing; empty state invites idea creation. |
| 12-03 · I want to help | Find an idea seeking participants and inspect expectations. → 12B | PR1 · proposals | Filter accepting=true with scope and roles needed. | No automatic enrollment; closed status explicit. |
| 12-04 · I have a new idea | Start a proposal if an existing one does not meet your question or method. → 12A | PR2 · proposals | Draft linked to question/limitation; check related ideas, no automatic dedup. | Guests can explore draft concept; auth to persist. |
| 12-05 · Example proposal: listening | Soundscape and participatory listening walks (illustrative). | PR1 · proposals | Method, stage, needs and origin; not an active collaboration. | Clearly distinguish example from published pilot. |
| 12-06 · Example proposal: water sampling | Potential field measurements (illustrative). | PR1 · proposals | Same schema; no invented participant counts. | No available sample results implied. |

## Screen 12A — Design an observation
*Turn a knowledge gap into a plan.*

**User job:** Create a proposal with method, collaborators, ethics and expected contribution.

**Entry/exit:** Back to 12; actions in the table define forward routes. All shared controls G01–G08 apply.

![Supplementary interaction-state sketch 12A; not a replacement for original main screen](v2-supporting-reference/12A.png)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 12A-01 · Research question | What do you want to understand, and why? | PR2 · proposals | Original text + origin question and limitation refs. | Unknown target variable allowed for creative inquiry; clarity required. |
| 12A-02 · Method and scope | Describe alternative sensing, survey, art or participatory method. | PR2 · proposals | Versioned method JSON schema, spatial/temporal scope and equipment. | No automatic field permissions or scientific feasibility. |
| 12A-03 · Participation and resources | Who should shape it? Skills, time, equipment and access needed. | PR2 · proposals | Requested roles/needs and resource notes; no actual partners assumed. | Not a commitment; review practical feasibility. |
| 12A-04 · Ethics and expected contribution | Consent, risks, permissions, who benefits, what remains uncertain. | PR2 · proposals/governance | Ethical considerations and expected evidence/knowledge types. | Unsafe/unapproved activity cannot be labelled ready. |
| 12A-05 · Save draft or request review | Persist after login; publication requires review and consent. → L | PR2,RV2 · proposals/reviews | Expected version and owner; lifecycle DRAFT -> REVIEW -> OPEN. | No new public proposal from anonymous guest. |
| 12A-06 · Browse related ideas | Check if a relevant proposal already exists. → 12C | PR1 · proposals | Authorized similar ideas; preserve draft in memory. | No automatic merge or deletion. |

## Screen 12B — Collaborative proposal
*Listening to a changing lake*

**User job:** Understand an idea, its needs and stage before explicitly offering to participate.

**Entry/exit:** Back to 12; actions in the table define forward routes. All shared controls G01–G08 apply.

![Supplementary interaction-state sketch 12B; not a replacement for original main screen](v2-supporting-reference/12B.png)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 12B-01 · Proposal overview | Illustrative acoustic inquiry, origin question, method and limitations. | PR3 · proposals | Exact proposal revision; status and visibility; demo only. | Closed, withdrawn or hidden proposals not joinable. |
| 12B-02 · How you could help | Potential field recording, ecological protocol or community context. | PR3 · proposals | Needs declared by owner/reviewed scope, not inferred partner availability. | No commitment by reading. |
| 12B-03 · Your offer | Describe what you can contribute and availability. | PR4 · proposals | Participation request draft; private to authorized decision makers. | No sensitive contact info needed in public. |
| 12B-04 · Request to participate | Sign in and explicitly send an offer; approval is separate. → L | PR4 · proposals | Unique pending request, role expectation, consent and status. | Duplicate idempotent, reject/withdraw/leave supported. |
| 12B-05 · Discuss or refine method | Explore related perspectives; discussion permission required for write. → 13 | PR5,KN1 · proposals/relationships | Versioned comments/refinements with author and scope. | No public draft discussion leakage. |

## Screen 12C — Browse observation ideas
*Find an idea that speaks to your question.*

**User job:** Compare ideas and their needs before deciding to contribute or create a distinct proposal.

**Entry/exit:** Back to 12; actions in the table define forward routes. All shared controls G01–G08 apply.

![Supplementary interaction-state sketch 12C; not a replacement for original main screen](v2-supporting-reference/12C.png)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 12C-01 · Question context | Water quality and sensory experiences are example inquiry gaps. | Q2,BL2 · questions/limitations | Exact origin scope and permitted question refs. | No active research claimed by fixture. |
| 12C-02 · Listening to a changing lake | Illustrative soundscape method; inspect what help would be needed. → 12B | PR1,PR3 · proposals | Eligible summary, stage and owner-declared needs, match rationale. | Browse is not a join request. |
| 12C-03 · Water sampling and field methods | Illustrative proposal concept; method and partnerships not yet established. | PR1 · proposals | Potential idea only; no verified sampling or active membership. | Unavailable means no eligible record, not no need. |
| 12C-04 · Life beneath the surface | Illustrative ecological survey idea; field protocol would need review. | PR1 · proposals | Scoped summary and prerequisites, no actual occurrence counts. | No implied field permissions. |
| 12C-05 · Start a distinct idea | Create a draft if existing ideas do not meet your purpose. → 12A | PR2 · proposals | Preserve question context, new draft not duplicate membership. | No automatic merging or publication. |

## Screen 13 — Collective Perspectives
*One place. Many ways of knowing.*

**User job:** Inspect relationships between actual contributions, not rankings of participants.

**Entry/exit:** Back to 12; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 13](original-mockups/13-collective.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 13-01 · Investigation question | How could we investigate changes in the lake? | Q2 · questions | Exact question revision and scope. | Withdrawn question suppressed in public view. |
| 13-02 · Knowledge constellation | Illustrative nodes: optical record, situated account, method challenge, ecology proposal, creative inquiry. | KN1 · relationships · A10 | Authorized versioned node/edge projection; filter before pagination/count. | Hidden nodes and edges absent; text list alternative. |
| 13-03 · Evidence threads | Chronological visible records with type, review state and provenance. | KN1,EV2 · relationships/provenance | Exact version links and relationship rationale, authorized history. | No collapsing into a single truth score. |
| 13-04 · Potential difference | A resident report and satellite indicator may concern different times or properties. | KN1,CP0 · comparison/relationships | Explicit attributed comparison/challenge, no automatic contradiction. | Do not infer causal disagreement from different observables. |
| 13-05 · Relationship detail | Supports, challenges, contextualizes, extends or raises a question; author and rationale required. | KN3 · relationships | Edge revision, source/target and review state. | No edge published if endpoint hidden. |
| 13-06 · Add a perspective | Return to participation gateway with current question. → 06 | DR0 · contributions | Carry context only, no auto-created contribution. | Role-independent access. |
| 13-07 · Read living investigation | Open the authorized narrative and unresolved questions. → 15 | ST1 · publication | Eligible story version or explicit unpublished state. | No draft content leaked to guest. |

## Screen 14 — Review, Dialogue & Governance
*How do we care for shared knowledge?*

**User job:** Separate personal submission management, assigned review, and public governance policies.

**Entry/exit:** Back to 13; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 14](original-mockups/14-governance.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 14-01 · My contributions | Sign in to track your own submitted revisions and feedback. → 14M | RV1 · reviews · A09,A10 | Actor-owned scoped list; private draft and status. | Guest sees login, not other people’s records. |
| 14-02 · Assigned review and dialogue | Only authorized assigned reviewers see review task and private context. → 14R | RV1,RV2 · reviews | Assignment derived from actor; exact revision; reviewer role not request input. | No self-review; conflict recusal; 404 hidden. |
| 14-03 · Observatory governance | Proposed policies for assignments, decisions, appeals, consent, retention and participation. | GV1 · governance | Published versioned policies and actual steward responsibilities once agreed. | Do not imply an existing board in fixture. |
| 14-04 · What is visible? | Publication eligibility is separate from type and scientific review. | CN1,GV1 · policy | Audience, consent, parent scope, safety and withdrawal intersection. | Reviewed ≠ proven; consent overrides review. |
| 14-05 · How to challenge a decision | Request clarification, submit revision or appeal; independent review. | RV3,RV4 · reviews | Authorized discussion and appeal records; exact version links. | Private notes not public; stale approvals blocked. |
| 14-06 · Withdrawal and privacy | Contributor can narrow consent or withdraw; controlled access blocked on commit. | RV5,CN2 · governance | Disclosure epoch, dependency suppression, outbox and containment status. | No claim of recalling downloaded copies. |
| 14-07 · Continue investigation | Return to public investigation narrative where eligible. → 15 | ST1 · publication | Current eligible projection. | Governance accessible without login. |

## Screen 14M — My contributions
*Your voice, your context, your choices.*

**User job:** Manage submitted revisions and consent; example of signed-in personal workspace.

**Entry/exit:** Back to 14; actions in the table define forward routes. All shared controls G01–G08 apply.

![Supplementary interaction-state sketch 14M; not a replacement for original main screen](v2-supporting-reference/14M.png)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 14M-01 · Contribution status | Illustrative: clarification requested for a first-person account. | RV1 · reviews | Owner-scoped submitted version and private status. | No public evidence of private draft. |
| 14M-02 · Reviewer feedback | Could you clarify the observation period? | RV1,RV3 · reviews | Scoped dialogue, exact revision and actor. | No real reviewer or existing submission. |
| 14M-03 · Reply or revise | Add clarification without overwriting original. | DR4,RV3 · contributions/reviews | New immutable revision, approval invalidated. | Conflict check expected revision. |
| 14M-04 · Send clarification | Demo navigation only; live write requires ownership and version. → 14 | RV3,DR4 · reviews | Authorized reply or new revision. | No automatic publication. |
| 14M-05 · Withdraw or narrow consent | Inspect consequences and explicitly confirm withdrawal. → 14W | RV5,CN2 · policy | Owner-authorized action; immediate disclosure deny. | No destructive demo operation. |

## Screen 14R — Assigned review
*Review context, not the worth of a person.*

**User job:** Illustrate a scoped reviewer task and exact decision workflow.

**Entry/exit:** Back to 14; actions in the table define forward routes. All shared controls G01–G08 apply.

![Supplementary interaction-state sketch 14R; not a replacement for original main screen](v2-supporting-reference/14R.png)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 14R-01 · Assigned revision | Illustrative task: first-person account, review context and consent. | RV1 · reviews | Assignment ID, permitted scope, original revision. | Role and conflict checks server-side, not profile. |
| 14R-02 · Review checks | Relevance, context, consent and privacy; scientific corroboration not established. | RV2 · reviews | Versioned checklist and decision rationale. | No universal credibility score. |
| 14R-03 · Decision and rationale | Request clarification, publish with context if eligible, restrict or decline with reasons. | RV2,RV4 · reviews | Review decision exact version; publish transition separate. | No self-approval, stale revision rejected. |
| 14R-04 · Record illustrative decision | Demonstrate review navigation, no real approval. → 14 | RV2 · reviews | Server actor assignment and policy checks. | No backend call in prototype. |

## Screen 14W — Withdrawal preview
*You can change how your knowledge is shared.*

**User job:** Make withdrawal consequences clear before a protected write.

**Entry/exit:** Back to 14M; actions in the table define forward routes. All shared controls G01–G08 apply.

![Supplementary interaction-state sketch 14W; not a replacement for original main screen](v2-supporting-reference/14W.png)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 14W-01 · Effect of withdrawal | Controlled access stops; linked claims or stories may be suppressed or revised. | RV5 · policy | Dependency preview from authorized graph; no public counts. | Previously downloaded copies cannot be recalled. |
| 14W-02 · Reason (optional) | You may give a reason or leave it blank. | RV5 · reviews | Minimized reason, private audit and retention policy. | No justification required to withdraw consent. |
| 14W-03 · Confirm withdrawal (demo) | Illustrate confirmation and return; no real deletion. → 14 | RV5 · policy | Atomic deny + outbox, owner identity, expected revision. | Immediate subsequent reads blocked; cleanup status separate. |
| 14W-04 · Cancel | Return without modifying consent. → 14M | local · web | No write. | No action triggered by viewing. |

## Screen 15 — The Living Investigation
*What do we know? What remains unknown?*

**User job:** Read a shareable, evolving narrative with traceable evidence and explicit unanswered questions.

**Entry/exit:** Back to 13; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 15](original-mockups/15-investigation.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 15-01 · Investigation header | Illustrative inquiry: understanding a changing lake. | ST1 · publication | Version, approved attribution, scope, as-of, published status. | No invented real revision or counts. |
| 15-02 · The place and observations | Illustrative geography and observation context, exact source refs in live mode. | ST1,EV2 · publication/evidence | Story blocks linked to authorized source versions, imagery license. | No verified local findings in demo. |
| 15-03 · Differences and limitations | Different observations need not measure the same thing; water quality remains unestablished. | ST1,BL2 · publication/limitations | Approved typed blocks, exact manifest/limitation refs, scope. | Quantitative claims require immutable result and review. |
| 15-04 · Perspectives | Scientific, situated, artistic and ecological records retain their types. | ST1,KN1 · publication | Eligible nodes/edges; consent and current publication state. | No unsupported synthesis; withdrawn blocks suppressed. |
| 15-05 · Unanswered questions | What measurements would help? What perspectives are missing? | ST1,Q2 · publication/questions | Open question records and versioned status. | Unknown not replaced with AI answer. |
| 15-06 · History and provenance | Inspect eligible earlier versions and source references. | ST1,EV2 · publication/provenance | Version history, dependency gate checked at every read. | Historical versions may be withheld after withdrawal. |
| 15-07 · Contribute or extend | Add a perspective to this investigation. → 06 | DR0 · contributions | Carry authorized question context. | No required account until save. |
| 15-08 · Explore unanswered atlas | Discover other questions and potential collaborations. → 16 | AT1 · atlas | Published generalized public inquiries only. | No fake global coverage or popularity ranking. |

## Screen 16 — The Unanswered Atlas
*What still needs to be understood?*

**User job:** Discover geographically situated public inquiries without implying empty places lack concerns.

**Entry/exit:** Back to 01; actions in the table define forward routes. All shared controls G01–G08 apply.

![Original visual reference 16](original-mockups/16-atlas.jpg)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| 16-01 · Search place or question | Explicit search of published inquiries only. → 16 | AT1 · atlas · A03,A10 | Public projection full-text and generalized region, no raw AOI. | Empty means no eligible published inquiries. |
| 16-02 · Focus filter | Open questions, observation gaps, contested interpretations or alternative proposals. | AT1 · atlas | Separate category, coverage, participation and investigation state. | No single severity score or ranking. |
| 16-03 · Atlas map | Illustrative map context; only approved generalized public records in live mode. | AT1,AT2 · atlas | Public projection GiST and fixed region filters, no restricted heatmaps. | Unassessed/empty not absence; no hidden record counts. |
| 16-04 · Inquiry list | Illustrative Agara Lake inquiry; no real global projects listed. | AT1 · atlas/publication | Authorized summary and cursor; map/list equivalent. | No fabricated pins/counts in live release. |
| 16-05 · Explore investigation | Open the selected public inquiry narrative. → 15 | AT2,ST1 · atlas/publication | Opaque inquiry ID resolves eligible story. | 404 for hidden/withdrawn; no existence leak. |
| 16-06 · Explore a new place | Start a fresh place-based question. → 02 | local · web | Reset transient AOI and selection on confirmation. | No saved data deleted by navigation. |

## Screen L — Sign-in handoff
*Keep your exploration, choose what to save.*

**User job:** Show the authentication boundary; no actual credentials collected in this prototype.

**Entry/exit:** Back to 02; actions in the table define forward routes. All shared controls G01–G08 apply.

![Supplementary interaction-state sketch L; not a replacement for original main screen](v2-supporting-reference/L.png)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| L-01 · Context preview | Transfer only the selected AOI, time, evidence and question if you confirm. | ES1 · identity/exploration · A09 | Encrypted one-time handoff, 15m TTL, browser-bound nonce, no geometry URL. | Shared computer warning; abandoned state expires. |
| L-02 · Continue as demo participant | Simulate sign-in and return to the intended task. → P | ES2 · identity | Live OIDC code/PKCE BFF session; demo local state only. | No automatic persistent save; no real account. |
| L-03 · Cancel and clear | Return to exploration; clear sensitive transient state if chosen. → 02 | ES3 · exploration | Invalidate handoff and local memory. | No retained sensitive draft on shared device. |

## Screen P — Disclosure preview
*Review exactly what you are sharing.*

**User job:** Consent checkpoint shared by all contribution pathways; explicit confirmation before a real submit.

**Entry/exit:** Back to 06; actions in the table define forward routes. All shared controls G01–G08 apply.

![Supplementary interaction-state sketch P; not a replacement for original main screen](v2-supporting-reference/P.png)

| Component ID / control | What user sees / does | API and module / ADR | Data source, collation and storage | Failure / acceptance |
|---|---|---|---|---|
| P-01 · Original and structured account | Inspect the contribution before submission; actual demo text stays in this page session. | DR2,DR3 · contributions | Exact draft revision, original and user-approved structure. | No AI overwrite; edit returns to correct pathway. |
| P-02 · Audience and attribution | Private / review only / investigation members / public after review. | CN1 · consent | Separate purpose, audience, attribution and location precision. | Default review only here; no public default. |
| P-03 · Reuse and AI choices | Separate redistribution, derivative use and optional AI assistance. | CN1 · consent | Explicit unchecked flags, policy version. | No inferred consent or rights transfer. |
| P-04 · Visibility preview | Public projection excludes unapproved identity, precise location and original restricted media. | CN1 · policy | Server-generated preview digest and effective audience. | Actual visible content must match accepted digest; stale 409. |
| P-05 · Submit for review (demo) | Demonstrate submission receipt; live guests authenticate first. → 14M | SB1,ES1 · contributions/reviews | Revision + consent + preview digest; one idempotent write. | No real upload, review, persistence or publication in demo. |
| P-06 · Edit contribution | Return to chosen pathway and preserve draft. → 06 | local · web | Local transient fields by view; live CAS draft. | No discard without confirmation. |

## End-to-end participant journeys and state
- Guest: 01→02 (large city discovery or small AOI)→03→03A visual→04 unassessed or eligible existing audit→05→06. Login L only on explicit protected action, restore context, confirm save/compute.
- Citizen: 06→07→P→L if guest→14M; original account, optional photo, approximate time, consent, clarify/revise/withdraw.
- Scientist: 06→08→P→14M; exact evidence, method, immutable external reference; CP gate for numerical claims.
- Artist: 06→09→P→14M; image or external sound/story, attribution and rights; no mandatory scientific proof.
- Ecologist: 06→10→P→14M; protocol and effort for non-detection; sensitive location default protected.
- Explorer: 06→11→P or 12; question persists without answer, AI optional.
- Collaborator: 05/11→12 browse first→12C→12B inspect and offer→L if needed; or 12A draft→L; browse never joins.
- Reviewer: 14→14R scoped assignment, decision/clarification, independent appeal; author 14M→14W withdrawal preview.
- Public reader: 16→15→13→06 or 12; visibility gates at every read.

## UX overlap decisions and retired controls
03 observation records, 03A comparison, 04 limitation audit, 05 question-specific pathways, 11 original question editor, 13 relations, 15 published narrative, 16 public discovery. 12 browse/help/create are intentions, not compulsory stages; 12A/B/C child routes. 14 public policies separate from authenticated 14M/R; 14W confirmation. Retire arbitrary remote URL tiles, guest live analysis, raw upload/code execution, 2 GB media, real-time unconfigured sources, automatic differences between incomparable sensors, unverified global markers/counts, universal trust score, role-based epistemic hierarchy, and faux scientific conclusions. Some v1 imagery depicts these; use v2 frames for fellowship submission.

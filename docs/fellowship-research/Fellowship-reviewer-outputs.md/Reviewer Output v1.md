# Blind Spot Observatory (BSO)
# Product, Challenge Alignment, Scientific Validation & UI Redesign Blueprint

**Document purpose:** Single source of direction for reviewing, planning and continuing BSO development  
**Project state supplied:** 30 November 2026  
**Architecture version supplied:** Consolidated v1.0  
**Target:** Mozilla Foundation Fellowship 2027–2028 / LAS Art Foundation — Experimental Planetary Observatory challenge  
**Status:** Product and implementation review blueprint — not a claim of completed validation

---

## 0. How to use this document

This document consolidates the current project direction, implementation state, challenge-alignment assessment, screenshot-based UI review, outstanding research questions and recommended next steps.

It is intended to be given to Claude Code alongside the BSO repository and the project's existing design, architecture, security, database, QA and research documents.

### Evidence labels used throughout

- **Implemented (reported):** The supplied project state says the module or capability is implemented. Claude must still inspect the current repository before relying on that statement.
- **Implemented; end-to-end validation pending:** Code/UI is reported complete, but dependent services, real data, workflows or downstream effects have not been demonstrated end to end.
- **Partially demonstrated:** Some elements exist, but the complete user-facing or scientific workflow is not established.
- **Not implemented / pending:** Explicitly identified as outstanding in the supplied state or research review.
- **Proposed:** A product or implementation recommendation, not an existing capability or commitment.
- **Unknown / must verify:** The supplied evidence is insufficient to make a claim.

Do not silently upgrade one status into another. In particular, a TypeScript-clean screen, an API endpoint, a passing unit test or a stored database record is not, by itself, evidence that a complete scientific or collaborative user journey works.

### Source basis

This blueprint is based on:
1. The BSO Project State supplied by the project owner, last verified 2026-11-30.
2. The project challenge and product direction developed in the preceding BSO research and architecture discussions.
3. The supplied screenshot montage of the current application.
4. The pending-work review supplied alongside this request.
5. The previously developed comprehensive UI QA and challenge-acceptance approach.

Where the current repository or live application has not been inspected in this session, this document treats the supplied project state and screenshots as reported evidence, not independent verification.

---

# PART I — PROJECT PURPOSE AND CHALLENGE

## 1. The challenge BSO is trying to address

The LAS Art Foundation / Mozilla challenge describes an experimental planetary observatory that brings open satellite and environmental data into an interface that makes visible:

- The scales and spatial resolutions at which observations are made.
- The assumptions and processing choices behind derived information.
- The uncertainty and limitations of sensing systems.
- The difference between observations, interpretations and speculation.
- The places, periods, variables and perspectives that are absent or poorly represented.

It should allow scientists, artists, ecologists, citizens and other participants to annotate datasets, identify blind spots and propose alternative observations.

The challenge is not simply to place satellite layers on a map. It asks how planetary knowledge is produced, whose knowledge is represented, what remains invisible, and how an observatory might support alternative ways of observing and interpreting the planet.

## 2. BSO product vision

**Blind Spot Observatory (BSO) is an open, evidence-centred and potentially federated investigation environment for examining how planetary and environmental knowledge is produced, interpreted, challenged and governed.**

BSO should connect existing satellite and environmental data sources with the reasoning around them. It should help people move from an initial question to evidence discovery, sensing-system inspection, responsible comparison, blind-spot identification, multiple interpretations, alternative observation proposals and accountable review.

BSO is not intended to become:

- Another satellite catalogue.
- A generic GIS viewer.
- A conventional environmental dashboard.
- A replacement for scientific data providers.
- A generic AI chatbot that claims to explain what imagery means.
- A universal ontology or data lake that must ingest everything.

Its distinctive role is an **investigation and interpretation layer** across existing sources and ways of knowing.

## 3. The BSO reasoning loop

The product should make this cycle understandable and usable:

1. **What do we observe?** Discover and register satellite or environmental evidence.
2. **How was this knowledge produced?** Inspect sensor characteristics, acquisition context, processing choices, assumptions and provenance.
3. **What does not fit, what is missing or uncertain?** Identify observation gaps, coverage gaps, detection limits, methodological limits and disagreement.
4. **What do different people know or interpret?** Bring scientific, ecological, situated and speculative contributions into the same investigation without treating them as equivalent evidence.
5. **What should we observe differently?** Propose field observations, alternative sensors, measurements, time windows, methods or research questions.
6. **What happens next?** Review, govern, document and potentially incorporate new observations into the next investigation cycle.

A blind spot should not be merely a record someone manually creates. It should be something a participant can **discover, investigate, explain, challenge and potentially address through another way of observing**.

## 4. What makes BSO distinctive

The differentiator is not simply the ability to display Sentinel-2 and Landsat, compute NDVI, compare layers or add annotations. Those capabilities already exist in many geospatial and remote-sensing tools.

The distinctive contribution is connecting:

- Evidence and its exact source/version.
- The sensing system and its capabilities.
- Processing and methodological assumptions.
- The limits of what can be inferred.
- Disagreements between sensors, processing choices and interpretations.
- Scientific, ecological, situated and artistic perspectives.
- Alternative questions and observations.
- Consent, review, withdrawal and stewardship.

The observatory should help a participant understand not only what a dataset shows, but also **what it cannot establish and why that matters**.

---

# PART II — CURRENT IMPLEMENTATION BASELINE

## 5. Reported repository and service state

As supplied on 2026-11-30:

- Repository is not yet a Git repository; `git init` and remote setup are deferred under D-06.
- Docker Compose infrastructure is used.
- PostgreSQL 16 with PostGIS is reported healthy.
- API is reported running at `127.0.0.1:8000`.
- Worker is reported running.
- Web application development server was previously verified at `localhost:5173`.
- MinIO storage service is not started; Docker Hub authentication is required before starting the storage profile.
- TiTiler service is not started.
- The supplied migration table says migrations through 0018 exist, while the running-services table reports the migration container head as 0016. This is an apparent state inconsistency that must be checked against the actual repository and database before further migration work.
- No Git commit exists.

**Important:** Do not assume the service state remains unchanged. Inspect it before testing or modifying anything.

## 6. Reported completed epics

The supplied project state reports the following as complete:

| Epic | Capability | Reported status | Important qualification |
|---|---|---|---|
| E00 | Repository bootstrap and Docker Compose | Complete | API health check reported 200 |
| E01 | Domain model, PostgreSQL/PostGIS migrations and core entities | Complete | Four integration tests reported passed |
| E02 | STAC provider adapters and evidence discovery | Complete | 29 tests reported passed; live fixtures fetched |
| E03 | Evidence registration and Sensor Passport API | Complete | 14 tests reported in detailed test table |
| E04 | Raster processing worker, provenance and manifests | Complete | Real-data scientific validation still needed |
| E05 | Limitation and observability records | Complete | API foundation present |
| E06 | Claims, disagreement and comparison assessment | Complete | API foundation present |
| E07 | Investigation workspace and Discovery Panel | Complete | 10 live Sentinel-2 results reported |
| E09 | Contribution and consent API | Complete | API tests reported |
| E10 | Review and withdrawal API | Complete | API tests reported |
| E11 | Observation proposals API | Complete | API tests reported |
| E12 | Provenance API | Complete | API tests reported |
| E13 | Alternative research questions API | Complete | API tests reported |
| E14 | Contributions and Proposals UI | Complete | TypeScript clean reported |
| E15 | Provenance and Questions UI | Complete | TypeScript clean reported |
| E16 | Create Investigation UI | Complete | TypeScript clean reported |
| E17 | Evidence Registration UI | Complete | TypeScript clean reported |
| E18 | Comparison Assessment UI | Complete | TypeScript clean reported |
| E19 | Processing Job UI | Complete | TypeScript clean reported |
| E20 | Comparison Visualisation | Complete at code/UI level | Full comparison experience and operational raster rendering still need validation |
| E21 | Review and Governance UI | Complete at code/UI level | Downstream governance consequences need validation |
| E22 | Limitation and Blind-Spot UI | Complete at code/UI level | Discoverability and connected blind-spot reasoning need validation |
| E23 | Spatial Annotation UI | Complete at code/UI level | Bounding-box input only; map integration and workflow need validation |

The supplied state reports **148 tests passed on 2026-11-30**. The detailed test table lists the test files and counts. Claude must rerun the current suite and report the actual result; do not assume the historical total still passes.

### 6.1 Existing application workflows reported

- Investigation list and create investigation form.
- Investigation detail tabs for Evidence, Comparisons, Processing, Claims, Limitations, Annotations, Contributions, Proposals, Provenance/Questions, Map and Discovery (the exact current tab order and labels must be inspected).
- STAC discovery through Copernicus Data Space and Earth Search.
- Evidence registration from discovery results.
- Evidence versions and Sensor Passport.
- Comparison assessment creation with evidence-version pickers, suitability and dimension assessments.
- Processing experiment/job submission, polling and manifest display.
- Raster layer picker for successful processing jobs, TiTiler URL construction and opacity controls.
- Claims and provenance trace.
- Investigation-level and evidence-version-level limitations.
- Bounding-box, temporal, whole-dataset and processing annotations.
- Contributions with explicit consent fields.
- Review history, status update and withdrawal workflow.
- Alternative questions and observation proposals.

### 6.2 Reported domain and scientific-integrity foundations

The data model and API work reportedly includes:

- Evidence identity separate from external catalogue item identity.
- Immutable evidence versions and source snapshots.
- Acquisition records and evidence assets.
- Sensor Passport assembly.
- Processing experiments, jobs, attempts, manifests and derived products.
- Provenance links between claims, evidence versions, acquisitions, sources and processing.
- Purpose-driven comparison assessments.
- Disagreement types for sensor, processing and evidence/interpretation disagreement.
- Limitation records and evidence-limitation links.
- Claims with evidence relationships.
- Epistemic classes: `EMPIRICAL`, `INFERRED`, `SITUATED`, `SPECULATIVE`.
- Suitability classes: `DIRECT`, `TRANSFORMED`, `CONDITIONAL`, `UNSUITABLE`.
- Contribution types: `OBSERVATION`, `INTERPRETATION`, `CHALLENGE`, `PROPOSAL`, `NARRATIVE`.
- Purpose-specific consent with explicit permissions for AI processing, redistribution and derivative use.
- Append-only review history.
- Withdrawal requests and governance dependencies.
- Alternative questions and observation proposals.
- Nullable unknown spatial and temporal values for proposals.
- Annotation types: spatial, temporal, whole-dataset and processing.

These are meaningful foundations. They do not yet prove that all relevant user journeys, scientific invariants or downstream restrictions work end to end.

## 7. Reported test baseline and discrepancies to reconcile

The supplied state reports 148 passing tests, including:

- Health endpoint: 1.
- E01 schema: 4.
- E02 catalogue: 29.
- E03 evidence: 14.
- E04 processing API: 10.
- E05 limitations: 11.
- E06 comparison: 9.
- E04 worker claim: 6.
- E04 worker NDVI: 13.
- E04 worker assets: 4.
- E09 contributions: 14.
- E10 reviews: 11.
- E11 proposals: 9.
- E12 provenance: 8.
- E13 questions: 5.

The epic summary sometimes reports cumulative totals at earlier milestones, while the detailed table gives the current total. Treat the detailed test table as the supplied final baseline, but verify actual collection and execution.

**Potential state inconsistencies to inspect:**

1. Migration head discrepancy: migration 0018 is described for annotations, but running-services table says database head 0016.
2. E02 known-bug section says live catalogue discovery is unvalidated, while E02 deliverables say live fixtures were fetched and E07 reports 10 live Sentinel-2 results. Reconcile what was validated: provider reachability, search, asset access, completeness and long-term reliability are different things.
3. D-03 is listed as awaiting approval in one table even though the new Copernicus endpoint is described as resolved and configured.
4. D-05 is listed as a pending feasibility gate even though Sentinel-2 discovery over Bellandur is confirmed; the cross-sensor pair and raster feasibility are not confirmed.
5. E20 is marked complete, but the implementation described is a raster layer picker, not the full comparison visualisation scope.
6. E21–E23 are marked complete at UI level, but the end-to-end governance, map annotation and blind-spot discovery experiences remain unproven.
7. MinIO/TiTiler are not running, so raster publication and rendering cannot be treated as operationally demonstrated.

Claude should create a verified current-state table from repository, database, services, tests and UI inspection. Do not resolve contradictions by guessing.

---

# PART III — CHALLENGE GAP ANALYSIS

## 8. Five major areas remain

The current application is substantially implemented, but the full challenge is not yet demonstrated end to end. The remaining work should be separated into five areas:

1. Scientific validation and evidence quality.
2. The actual blind-spot investigation experience.
3. Interoperability and federation.
4. Community collaboration and governance in practice.
5. Operational readiness, reproducibility and sustainability.

AI and interpretation safeguards are an additional cross-cutting research and design area.

## 9. Scientific validation and evidence quality

**Priority: P0 — resolve before claiming a scientifically defensible demonstrator.**

The architecture has a good scientific-integrity foundation, but several scientific claims need to be demonstrated with real data and independent checks.

| Pending item | Why it matters | Completion evidence |
|---|---|---|
| Sentinel-2 processing validation | E04 implements NDVI and baseline-aware scaling, but real-data fixtures are needed | Validate band selection, scale/offset, nodata, masks, CRS and output against trusted reference calculations |
| Landsat processing validation | Cross-sensor analysis depends on correct Landsat Collection 2 scaling and QA masking | Implement and test correct conversion and quality-mask handling |
| Cross-sensor data feasibility | Sentinel-2 discovery is confirmed; usable Sentinel-2/Landsat pairs are not | Identify actual overlapping acquisitions over the AOI, with dates, coverage and usable assets |
| AOI-specific coverage | Scene cloud cover is not valid coverage over the lake | Calculate valid pixels within AOI; distinguish cloud, shadow, nodata and outside coverage |
| Comparison validity | Difference maps can look convincing while being scientifically misleading | Validate spatial, temporal, spectral, processing and quality compatibility before interpreting differences |
| Uncertainty representation | A number or colour ramp alone does not communicate uncertainty | Show missing metadata, measurement limitations, processing uncertainty and interpretation uncertainty separately |
| Raster service operation | MinIO and TiTiler are not currently reported as running | Demonstrate storage, tile service access, rendering, failure handling and reproducibility |

### 9.1 A defensible Bellandur benchmark

Build a small benchmark rather than trying to demonstrate every sensor and variable:

1. One Sentinel-2 observation.
2. One Landsat observation, only if a suitable pair exists.
3. Exact source metadata and asset references.
4. A common AOI and explicitly defined time window.
5. A reproducible processing configuration and software version.
6. Independent checks of derived values.
7. Valid-pixel coverage within the AOI.
8. Documented limitations and uncertainty.
9. A clear explanation of what the comparison can and cannot establish.

Do not force a cross-sensor comparison if the data do not support one. A documented finding that a candidate pair is unsuitable is a valid observatory result.

### 9.2 Scientific invariants that must be visible in the product

- Non-detection is not proof of absence.
- Unknown is not zero.
- Native sensor resolution is not the same as display or resampled resolution.
- Scene cloud cover is not AOI valid coverage.
- Processing success does not imply scientific suitability.
- NDVI is not a direct measurement of ecological health.
- A numerical difference is not, by itself, proof of ecological change.
- A missing asset is not automatically evidence that the phenomenon is absent.
- A map colour ramp must not imply certainty that the data do not support.
- Comparison must be question-specific and versioned.
- A comparison must preserve source versions, processing versions and masks.
- Uncertainty types should not be collapsed into one generic confidence score.

### 9.3 E20: distinguish current implementation from the target comparison experience

E20 is reported complete. The described implementation:

- Lists successful processing jobs.
- Fetches manifests when layers are enabled.
- Constructs TiTiler tile URLs.
- Supports layer toggles and opacity.
- Provides graceful messaging if TiTiler is not running.

This is useful, but it is not yet the full comparison experience from the research and QA plan.

The target experience should investigate the feasibility and value of:

- Side-by-side comparison.
- Swipe comparison.
- Difference maps where scientifically justified.
- Common-valid coverage.
- Separate validity masks.
- Cloud/shadow/nodata/outside-AOI distinction.
- Temporal alignment and acquisition-date context.
- Processing and resampling disclosure.
- Compatibility and suitability explanation.
- Disagreement interpretation.
- Clear warnings when comparison is conditional or unsuitable.

Do not implement every visualisation by default. First establish which are scientifically valid for the available data and useful for the chosen research question.

## 10. Make blind spots the centre of the experience

**Priority: P0 — central to the challenge.**

E22 and E23 are now reported implemented. However, having a limitation form is not the same as helping a participant discover what a sensing system cannot tell them.

### 10.1 Blind-spot dimensions to represent

| Dimension | Bellandur Lake example | What BSO should reveal |
|---|---|---|
| Observation absence | No usable acquisition during a period | When observations are missing |
| Coverage absence | Part of lake or shoreline outside valid coverage | Which areas are not represented |
| Detection limitation | A feature is too small or subtle for a sensor | What the sensor may not detect |
| Temporal limitation | A pollution event occurs between satellite passes | What revisit interval could miss |
| Ecological limitation | NDVI measures vegetation greenness, not overall wetland health | What the selected variable cannot establish |
| Methodological limitation | Cloud masking or resampling changes usable signal | How processing choices affect results |
| Knowledge limitation | Local ecological observations are not represented in satellite data | Which perspectives or observations are missing |
| Interpretive uncertainty | Two people interpret the same image differently | Where explanations remain contested |

The current E22 model has five categories:

- `OBSERVATION_AVAILABILITY`
- `DETECTION_CAPABILITY`
- `INTERPRETATION_CAPABILITY`
- `PROCESSING`
- `GOVERNANCE`

This is a useful starting taxonomy, but the interface and possibly the domain profile should make the distinctions above understandable. Do not add new enums or migrations automatically; first inspect whether existing categories plus structured attributes can represent them safely.

### 10.2 Required blind-spot experience

A participant should be able to:

1. Discover possible blind spots from the investigation question.
2. Discover them from map coverage and observation timelines.
3. Discover them from a Sensor Passport.
4. Discover them while comparing evidence.
5. Discover them from processing manifests and masks.
6. Record a blind spot manually where appropriate.
7. Explain why it exists and what evidence supports the assessment.
8. Link it to exact evidence versions and relevant claims.
9. Identify which conclusions are affected.
10. Add a spatial, temporal or processing-stage annotation.
11. Connect it to an alternative question.
12. Create an observation proposal intended to address it.
13. Evaluate whether the proposed observation would address the limitation or merely expose another one.

The UI should make clear whether a blind spot is:

- Automatically derived from measurable data availability or coverage.
- Suggested by a rule or analysis.
- Reported by a participant.
- Inferred from a method or sensor capability.
- Contested by another participant.

Never present an automatically suggested blind spot as a confirmed scientific fact without supporting evidence and appropriate review.

### 10.3 The blind-spot reasoning journey

The interface should guide the participant through:

**What did we observe?**

↓  

**What could this sensor or method not observe?**

↓  

**What knowledge or perspective is missing?**

↓  

**What alternative observation would help?**

↓  

**Would that observation resolve the uncertainty — or expose another one?**

### 10.4 E23 spatial annotation status

E23 is reported to support:

- Bounding-box spatial annotations.
- Temporal annotations.
- Whole-dataset annotations.
- Processing annotations.
- Optional evidence-version links.
- Epistemic class.

Known limitation: no free-draw polygon tool; bbox input is currently used.

Still verify:

- Annotations are visible in the map, not merely stored and listed.
- Selecting an annotation highlights its spatial/temporal context.
- An annotation can be reached from related evidence, comparison or blind spot.
- Evidence-version links remain exact and stable.
- The author and creation time are visible where required.
- An annotation's original context is not silently changed when evidence versions change.
- Temporal intervals and spatial geometry are validated and displayed correctly.
- The product communicates the difference between an annotation about a dataset and a measurement made by that dataset.

Free-draw geometry is a possible later enhancement, not an automatic prerequisite for the fellowship demonstrator.

## 11. Interoperability and federation

**Priority: P1 — important for the observatory vision.**

BSO should not replace existing satellite catalogues, environmental platforms or scientific tools. It should connect them through a common investigation and interpretation layer.

STAC adapters and source snapshots are a beginning. Two catalogue adapters do not yet constitute a federated observatory.

### 11.1 Pending interoperability work

- Define a stable BSO observation/evidence profile.
- Map external metadata into a common representation without losing source-specific fields.
- Preserve source identity, licence, attribution, original metadata and exact versions.
- Demonstrate evidence from more than one provider in one investigation.
- Define how external organisations can contribute catalogues, observations, annotations or interpretation services without transferring ownership of their data to BSO.
- Define handling for unavailable sources, changed catalogue metadata and withdrawn/restricted evidence.
- Document how BSO links to existing standards and APIs.
- Demonstrate a small cross-provider workflow rather than implementing a broad federation platform prematurely.

### 11.2 Standards foundations

These are foundations to map to, not a checklist requiring every standard to be fully implemented in M1.

| Standard / vocabulary | Potential role in BSO |
|---|---|
| STAC | Discover and describe geospatial assets |
| OGC API standards | Interoperable geospatial services and access |
| SOSA/SSN | Describe sensors, observations and procedures |
| QUDT | Units and quantities |
| CF Conventions | Climate and geospatial data variables/metadata |
| SKOS / GCMD | Controlled vocabularies and environmental concepts |
| PROV-O | Provenance relationships |
| W3C Web Annotation | Structured annotations and their targets |

The next meaningful deliverable is an interoperability profile and one working cross-provider demonstration, not a premature microservices or federation rewrite.

## 12. Collaboration, situated knowledge and governance in practice

**Priority: P1 — substantial APIs and UI are reported, but real collaboration is unproven.**

E09–E15 and E21 reportedly provide:

- Contributions as observations, interpretations, challenges, proposals and narratives.
- Purpose-specific consent.
- Explicit permissions for AI processing, redistribution and derivative use.
- Append-only reviews.
- Withdrawal requests and steward decisions.
- Alternative questions and observation proposals.
- Epistemic classes distinguishing empirical, inferred, situated and speculative contributions.

These capabilities are a foundation. They do not establish that different people can genuinely work together through the system.

### 12.1 Multi-perspective Bellandur investigation

Use one investigation and deliberately test different perspectives. These are proposed roles for a demonstration, not confirmed collaborators.

| Participant role | Example contribution |
|---|---|
| Remote-sensing scientist | Questions spatial/spectral suitability of NDVI or comparison assumptions |
| Ecologist | Identifies ecological variables that NDVI cannot establish |
| Local observer | Records a time-specific observation or change, with appropriate consent |
| Artist / visual researcher | Questions how map colours, boundaries and visual framing shape interpretation |
| Steward / reviewer | Reviews contribution rights, consent, status and proposed changes |
| Investigation researcher | Connects evidence, claims, limitations and alternative questions |

### 12.2 Contributions must interact, not just coexist

It should be possible to demonstrate that:

- A local observation challenges or contextualises a satellite-derived claim.
- An ecologist identifies a limitation in the research question.
- A scientist responds to that limitation.
- An artist or visual researcher questions the representation.
- A participant proposes another way to observe.
- The proposal references the blind spot or disagreement that motivated it.
- A reviewer can accept, reject, restrict or request revision without erasing the original contribution.
- The investigation retains the history of how interpretations and decisions changed.

Avoid fake claims of participation. Synthetic contributions may be used for testing and clearly labelled demonstration scenarios, but must not be presented as real community research.

### 12.3 Governance beyond the form

Verify that consent and withdrawal have consequences throughout the system.

If a contributor withdraws permission, test:

- Public contribution views.
- Linked annotations.
- Linked claims and derived outputs.
- Map layers and cached tiles.
- Exports and downloads.
- Search indexes and future AI retrieval.
- Copies or summaries generated for other users.
- Steward explanation of what was withdrawn, restricted or retained and why.

The project state records governance dependencies and withdrawal workflows, but does not establish that every downstream surface is protected.

The system should distinguish:
- A withdrawal request.
- A steward decision.
- A completed action.
- A failed or partial containment.
- A dependency that cannot be deleted but must be restricted or redacted.

Do not claim complete deletion or containment unless every relevant downstream system has been checked.

### 12.4 Collaboration and stewardship plan

The previously discussed plan is to use the first quarter of the fellowship period for discussions with relevant scientists, ecologists, local groups, artists and potential infrastructure partners.

Turn this into a concrete plan:

- Who should be invited and why?
- What can each group contribute?
- Which decisions should be made collectively?
- Who has authority over sensitive contributions?
- What participation and compensation/accessibility considerations apply?
- Who maintains the platform and data relationships after the fellowship?
- What governance model is appropriate for different data and contribution types?

Do not claim community participation or co-governance until it has actually happened. State these as planned activities where appropriate.

## 13. AI, interpretation and epistemic safeguards

**Priority: P1 research direction; implementation scope must be justified.**

AI should not become an authority that tells users what a satellite image means. BSO's distinctive value is preserving multiple interpretations and making uncertainty inspectable.

The current project state does not describe a dedicated AI interpretation system. Do not rush to add a chatbot.

Potentially useful, bounded AI assistance:

- Identify missing metadata.
- Flag potential limitations or suspicious comparisons for human review.
- Suggest research questions participants might investigate.
- Translate technical sensor metadata into accessible explanations.
- Summarise disagreements without resolving them prematurely.
- Help navigate provenance and evidence relationships.
- Identify whether a generated statement is supported by source evidence or is a hypothesis.

If AI is introduced:

- Clearly label generated explanations and hypotheses.
- Preserve source references and exact inputs.
- Record model/version and prompt or method where appropriate.
- Respect purpose-specific consent and AI-processing permissions.
- Do not use restricted contributions for retrieval, training, inference or derivative generation where permission does not allow it.
- Do not convert speculative contributions into empirical findings.
- Do not collapse competing interpretations into one authoritative answer.
- Provide human review and correction pathways.

---

# PART IV — PRODUCT EXPERIENCE AND INFORMATION ARCHITECTURE

## 14. Critical review of the supplied UI screenshots

The screenshot montage shows an application with a working investigation shell and a series of tabs and forms. The supplied project state describes many of the underlying workflows as implemented.

### 14.1 What is working in the current direction

The UI has useful foundations:

- An investigation is the organising context.
- Evidence, comparisons, processing, claims, limitations, annotations, contributions and proposals are separated into understandable areas.
- The interface exposes the research question.
- Evidence registration is connected to discovery.
- Comparison suitability is explicit rather than hidden.
- Processing jobs and manifests are inspectable.
- Limitations and annotations have dedicated workflows.
- Contributions have consent controls.
- Review and withdrawal functions are represented.
- Provenance and alternative questions are part of the investigation.

This is a good functional foundation. The concern is not that the application has no product structure. The concern is that the structure still reads like a set of feature tabs and CRUD forms rather than one coherent planetary investigation.

### 14.2 Main weaknesses visible in the supplied screenshots

The following are design-review observations from the supplied screenshot montage, not results from moderated usability testing.

1. **Feature-tab orientation:** Users are presented with many peer-level tabs. The navigation reflects implementation modules more than the participant's reasoning journey.
2. **Empty-state experience:** Several tabs show little content and generic empty states. They do not sufficiently explain what the user can do next or why the empty state matters.
3. **Forms dominate:** Comparison, limitation, annotation, contribution and proposal creation are largely form-oriented. They capture records but do not yet make relationships and consequences visually obvious.
4. **Map is underused:** The map appears as a location view rather than the shared spatial workspace connecting evidence, coverage, annotations, blind spots and interpretations.
5. **Blind spots are still a tab:** The central challenge concept does not yet appear to drive the investigation overview or map experience.
6. **Scientific context is not sufficiently visible:** Sensor, resolution, acquisition, processing, uncertainty and compatibility information need a stronger hierarchy and progressive disclosure.
7. **Cross-perspective experience is weak:** Contributions and proposals appear as lists/forms. The screenshots do not demonstrate a discussion or reasoning graph connecting evidence, claims, limitations and responses.
8. **Visual hierarchy is modest:** The UI appears functional and relatively sparse, but typography, spacing, section hierarchy, information density and visual emphasis need refinement.
9. **Non-specialist accessibility is unclear:** Technical labels and form fields may be understandable to specialists but do not consistently explain the meaning or consequences to ecologists, local observers, artists or citizens.
10. **Operational visualisation is not demonstrated:** E20 relies on TiTiler URLs, but the service is reported not running. The screenshot evidence does not establish a working end-to-end raster comparison.

### 14.3 Overall assessment

The screenshots show a credible early research application and implementation progress. They do not yet show the full BSO product experience described in the challenge.

Do not interpret the following subjective scores as formal usability metrics:

| Dimension | Current indicative assessment |
|---|---:|
| Alignment with researched architecture | 8/10 |
| Breadth of reported implemented capabilities | 8/10 |
| Scientific workflow expressed in UI | 5/10 |
| Blind-spot exploration experience | 3/10 |
| Collaboration experience | 4/10 |
| Accessibility for non-specialists | 4/10 |
| Visual design maturity | 5/10 |
| Demonstrated end-to-end LAS challenge alignment | 5/10 |

These are review judgements from the screenshots and project state. A proper assessment requires live UI inspection and user testing.

## 15. Proposed information architecture

Do not create a disconnected second application or discard the existing modules. Reorganise the experience around the investigation and the participant's reasoning journey.

Proposed primary investigation areas:

1. **Overview** — question, AOI, investigation status, evidence summary, key findings, open blind spots and next actions.
2. **Observations** — discovery, registered evidence, Sensor Passports, acquisition timelines and source details.
3. **Compare** — comparison purpose, suitability, compatibility, visual comparison, masks and disagreement.
4. **Blind Spots** — missing observations, coverage, detection limits, methodological limits, knowledge gaps and uncertainty.
5. **Interpretations** — claims, contributions, challenges, situated knowledge, epistemic class and provenance.
6. **Observe Next** — alternative questions, observation proposals and whether a proposed method addresses a known limitation.
7. **Governance** — consent, review, withdrawal, restrictions, steward decisions and audit history.

Processing and provenance should remain accessible in the relevant context rather than being treated as isolated developer-oriented destinations. They may remain dedicated secondary views where appropriate.

The exact navigation labels and grouping should be tested with users. This is a proposed IA, not a requirement to rename every route or backend module.

## 16. Investigation overview: the most important redesign

The investigation overview should immediately answer:

- What question are we investigating?
- What area and period are in scope?
- What observations have been registered?
- What is currently known?
- What remains uncertain or unobserved?
- Which comparisons are suitable, conditional or unsuitable?
- Which blind spots need attention?
- What perspectives have contributed?
- What should happen next?

Proposed overview sections:

### A. Investigation identity
- Title and research question.
- AOI map and spatial extent.
- Time window.
- Investigation status.
- Data/source scope.

### B. Observation summary
- Number and types of observations.
- Providers and sensors represented.
- Acquisition date range.
- AOI coverage summary, only if actually calculated.
- Missing or unavailable data warnings.

### C. Key blind spots
- Most consequential limitations.
- Whether they were measured, inferred, suggested or participant-reported.
- Related evidence and claims.
- What could address them.

### D. Comparison status
- Assessments and suitability.
- Important compatibility warnings.
- Available visual layers.
- Explicit indication where comparison is not defensible.

### E. Interpretations and perspectives
- Claims and evidence links.
- Contributions by type and epistemic class.
- Challenges and unresolved disagreements.
- Review status.

### F. Next actions
- Inspect an observation.
- Compare evidence.
- Investigate a blind spot.
- Add an annotation.
- Invite or add a contribution.
- Propose an alternative observation.

Avoid a generic SaaS dashboard full of arbitrary metrics. Every summary should support a meaningful research decision.

## 17. The map as a shared investigation workspace

The map should become a central context for spatial reasoning, not just a location marker.

Potential layers and interactions:

- AOI boundary.
- Observation footprints.
- Valid data coverage.
- Cloud, shadow, nodata and outside-coverage masks where available.
- Derived raster layers.
- Comparison and difference layers where scientifically justified.
- Spatial annotations.
- Blind-spot regions.
- Participant observations, subject to consent and visibility rules.
- Selected evidence and claim context.

Interactions:

- Select an observation to inspect its Sensor Passport.
- Select a coverage gap to understand why it is missing.
- Select an annotation to inspect its description, epistemic class, author and temporal scope.
- Select a blind spot to see related evidence, claims and proposals.
- Compare layers without hiding important validity masks.
- Filter by time, sensor, evidence type or epistemic class where useful.

The map should not imply that all layers have the same spatial resolution, validity or epistemic status. Visual styling must distinguish observations, derived products, annotations and interpretations.

## 18. Blind Spot Explorer: central product experience

The Blind Spot Explorer should be a first-class experience.

A useful layout could include:

- **Map / spatial context:** where the blind spot applies.
- **Timeline:** when evidence exists and when it is missing.
- **Blind-spot explanation:** what is unknown or unobservable and why.
- **Evidence context:** exact versions, sensors, sources and processing.
- **Affected reasoning:** claims, comparisons and conclusions that depend on it.
- **Perspectives:** who identified or challenged it.
- **Possible next observations:** alternative data, fieldwork, measurements or methods.
- **Status and review:** participant-reported, system-suggested, reviewed, contested or addressed.

Do not show a blind spot as a confirmed fact if it is only a hypothesis. Distinguish its origin and review state.

## 19. Scientific comparison experience

A comparison should begin with a question, not a pair of layers.

The UI should help the user understand:

- Why these observations are being compared.
- Which exact evidence versions are involved.
- Spatial, temporal, spectral, processing and quality compatibility.
- What transformations or resampling were applied.
- Whether valid coverage overlaps.
- What masks and nodata rules apply.
- Whether suitability is direct, transformed, conditional or unsuitable.
- What a numerical disagreement means for the chosen question.
- What cannot be inferred.

Potential comparison views:

- Side-by-side maps.
- Swipe comparison.
- Layer overlay with opacity.
- Difference map, only where scientifically justified.
- Common-valid-area view.
- Coverage and mask view.
- Acquisition timeline.
- Compatibility and uncertainty panel.

The comparison should retain a clear distinction between a visual difference, a sensor disagreement, a processing disagreement and an interpretation disagreement.

## 20. Evidence and Sensor Passport experience

The evidence view should support two levels of detail.

**Readable summary:**
- What is this observation?
- Which sensor/platform produced it?
- When was it acquired?
- What area does it cover?
- What variables/bands are available?
- What are the important limitations?

**Technical details:**
- Provider and collection.
- Original item identity and source snapshot.
- Exact evidence version.
- Acquisition metadata.
- Native ground sampling distance or resolution metadata, where actually available.
- Band names, units and wavelengths, where supplied.
- Processing level.
- Asset availability and access constraints.
- Quality and cloud information.
- Provenance and derived-product links.
- Missing metadata and unknown values.

Never invent missing sensor characteristics. Make unknown metadata explicit.

## 21. Claims, interpretations and disagreement experience

Claims should not appear as isolated text cards.

The UI should show relationships:

- Claim → supporting evidence.
- Claim → challenging evidence.
- Claim → qualifying/contextualising evidence.
- Claim → relevant limitations.
- Claim → disagreement.
- Claim → provenance.
- Claim → contributions or alternative interpretations.

A reasoning graph or linked evidence panel may help, but avoid an unreadable network diagram. Start with clear, expandable relationships and filters.

Preserve distinctions between:
- Empirical observation.
- Inference.
- Situated knowledge.
- Speculation.
- Review status.
- Scientific suitability.

Epistemic class is not a quality ranking. Review status is not an epistemic class.

## 22. Contributions and governance experience

The contribution experience should make it easy to understand:

- What type of contribution is being made.
- What it refers to spatially and temporally.
- Which evidence, limitation, claim or disagreement it relates to.
- Its epistemic class.
- Who can access it and for what purposes.
- Whether AI processing is allowed.
- Whether redistribution and derivative use are allowed.
- What review status means.
- How to revise or withdraw it.

Use plain-language explanations alongside technical controls.

Reviewers and stewards need a coherent workflow, not only controls embedded inside contribution cards. Consider a review queue and a contribution detail view with immutable history, decisions and dependencies.

## 23. Observe Next: alternative questions and proposals

Proposals should be visibly connected to the limitation or disagreement that motivated them.

For each proposal, show:

- Originating blind spot or disagreement.
- Research question.
- Target variables.
- Proposed method.
- Whether it is exploratory.
- Spatial and temporal scope, including unknown values.
- Required instrument, fieldwork or data source, if known.
- What uncertainty it might reduce.
- What uncertainty it cannot resolve.
- Review and implementation status.

An accepted proposal is not evidence that fieldwork happened. Preserve that distinction in the UI.

---

# PART V — DESIGN FOR DIFFERENT PARTICIPANTS

## 24. User categories and their needs

The same investigation should support different levels of detail and different ways of contributing.

| User | Main need | BSO should provide |
|---|---|---|
| Remote-sensing scientist | Sensor metadata, processing, uncertainty, comparison validity | Advanced evidence inspection, band information, processing parameters, coverage and provenance |
| Ecologist | Ecological relevance and limits of satellite-derived variables | Plain-language explanations, ecological context, field observations and alternative variables |
| Local observer / citizen | Easy way to record what they know about a place | Map-first contribution, accessible language, clear consent and privacy controls |
| Artist / visual researcher | How data representation shapes interpretation | Layer exploration, visual comparisons, annotations, alternative narratives and speculative contributions |
| Investigation owner / researcher | Organise evidence, questions, claims and results | Investigation overview, provenance, research timeline and exportable records |
| Steward / reviewer | Rights, consent, review and accountability | Review queues, contribution history, withdrawal, restrictions and dependency visibility |

## 25. Two levels of interaction, one shared investigation

### Exploration mode

For people who are not remote-sensing specialists:

- Understand what the satellite observed.
- Explore where observations are available.
- See what is missing.
- Read different interpretations.
- Add an observation or challenge.
- Suggest another way to investigate.

### Research mode

For technical and scientific users:

- Inspect sensor characteristics.
- Examine acquisition and processing metadata.
- Assess compatibility.
- Inspect raster layers and valid coverage.
- Compare numerical results.
- Trace provenance and processing parameters.
- Create and review claims.

These should not become two disconnected applications. They should be different levels of detail over the same investigation and evidence model.

Example: an ecologist sees “This observation cannot establish water quality” and can expand to inspect the spectral, temporal and methodological explanation behind that limitation.

Do not hide scientific complexity. Make it progressively accessible.

## 26. Accessibility and inclusive interaction requirements

- Use plain-language explanations for specialist terms.
- Explain why a field is requested and how it will be used.
- Avoid relying on colour alone for epistemic class, suitability or status.
- Use accessible contrast and keyboard navigation.
- Provide meaningful focus states.
- Make map alternatives available through lists and textual summaries.
- Do not require precise map interaction for every contribution.
- Support low-bandwidth and partial-data states where feasible.
- Make consent and withdrawal understandable before submission.
- Avoid assuming that every participant has a technical account or scientific vocabulary.
- Consider language, literacy, device and accessibility needs during future participant research.

---

# PART VI — VISUAL DESIGN DIRECTION

## 27. Design principles

The application should feel like a thoughtful research observatory: clear, exploratory, credible, accessible and scientifically rigorous.

Avoid:
- Generic SaaS administration dashboard patterns.
- Excessive tab proliferation.
- Large forms as the default interaction.
- Arbitrary KPI cards.
- Decorative maps that do not support reasoning.
- Colour ramps that imply certainty.
- Treating all data and contributions as equivalent.
- Dense technical metadata with no explanation.
- Empty states that simply say “No records found”.

Prefer:
- Strong typographic hierarchy.
- Clear investigation context.
- Map and timeline as meaningful spatial/temporal context.
- Progressive disclosure.
- Linked evidence and interpretation.
- Explicit uncertainty and data-quality explanations.
- Consistent visual language for evidence, derived products, claims, limitations and contributions.
- Useful empty, loading, error, partial and restricted states.
- Responsive layouts.
- Accessible colours and labels.

## 28. Visual system requirements

Claude should inspect the existing design tokens before proposing changes.

Review:
- Typography scale and line length.
- Spacing system.
- Page and panel widths.
- Cards and section containers.
- Form controls and validation.
- Buttons and action hierarchy.
- Epistemic class tokens.
- Suitability tokens.
- Status indicators.
- Map controls and legends.
- Empty/loading/error states.
- Responsive breakpoints.
- Accessibility and WCAG contrast.

Do not replace the existing design system without a reason. Identify what can be retained and what needs revision.

## 29. Empty and partial states should teach the product

Examples:

**No observations yet**
Explain how to discover observations and what source/time/AOI filters mean.

**No comparison yet**
Explain that comparison starts with a research purpose and at least two evidence versions. Provide a relevant next action.

**No blind spots recorded**
Do not imply that no blind spots exist. Explain that limitations may be unrecorded and guide the user to inspect coverage, sensor capabilities and research assumptions.

**No contributions yet**
Explain who can contribute and what kinds of knowledge can be represented.

**TiTiler unavailable**
Explain that raster visualisation is currently unavailable while retaining metadata and manifest access. Do not show a broken map as if it were valid.

**No valid data in AOI**
Distinguish no acquisition, no asset, no coverage, masked data and failed processing.

---

# PART VII — TECHNICAL AND ARCHITECTURAL DIRECTION

## 30. Architecture recommendation

**Do not redesign the architecture at this stage.** The current modular-monolith direction is appropriate for the M1 demonstrator unless repository inspection reveals a concrete blocker.

The researched architecture direction is:

- Python/FastAPI modular monolith.
- PostgreSQL/PostGIS as authoritative domain store.
- STAC adapters for discovery.
- Immutable evidence versions and source snapshots.
- Object storage for COG, Zarr, GeoParquet, manifests and exports as justified.
- Python raster processing workers.
- PostgreSQL job queue using `FOR UPDATE SKIP LOCKED`, leases and fencing.
- React frontend.
- MapLibre GL JS for spatial interaction.
- TiTiler for COG tile serving when operationally configured.

Avoid introducing Kafka, Kubernetes, Redis, Celery, Airflow, Neo4j or microservices into M1 unless a specific requirement and measured constraint justify them.

The remaining challenge is to make the existing components behave as one coherent observatory, not to add infrastructure for its own sake.

## 31. Important architecture and data invariants

- Evidence stable identity is separate from external STAC item identity.
- Evidence versions and source snapshots preserve what was known at the time.
- Derived products link exact input versions, method, parameters and environment.
- Processing jobs are idempotently submitted and safely claimed.
- At-least-once execution is acceptable only with idempotent publication and fencing.
- Scientific comparison is purpose-driven and versioned, not merely pixel subtraction.
- Compatibility considers spatial, temporal, spectral, processing and quality dimensions.
- Sensor, processing and interpretation disagreement are distinct.
- Numerical metrics are not substitutes for question-specific relevance.
- Epistemic class is not a quality score.
- Review state is separate from epistemic class.
- Non-detection is not absence.
- Unknown is not zero.
- Native resolution is not display/resampled resolution.
- Scene cloud cover is not AOI valid coverage.
- Consent restrictions must propagate to derivatives, caches, tiles, embeddings, exports and AI retrieval.
- A withdrawal request is not the same as a completed downstream action.
- Missing lineage must not be fabricated.
- Missing metadata must remain explicitly unknown.

## 32. Security, privacy and governance checks

The supplied state describes an SSRF guard for catalogue/asset URLs, explicit consent fields and governance dependencies. Claude must inspect actual security implementation and test:

- SSRF protections across discovery, asset access, redirects and processing.
- Host allowlists and DNS rebinding considerations.
- Authentication and authorization decision D-04.
- Steward-only operations.
- Investigation and contribution access controls.
- Consent enforcement at every data-use path.
- Restricted contribution handling in API responses.
- Withdrawal and derivative containment.
- Logging without leaking sensitive contribution content.
- Secrets and credentials management.
- CORS, CSRF and session/token handling as applicable.
- Export, tile and cache access restrictions.

Do not claim the product is secure or privacy-complete based only on the existence of a security module or consent fields.

## 33. Decisions and state items to reconcile

| Decision / item | Supplied state | Required action |
|---|---|---|
| D-01 Backend language | Resolved: Python/FastAPI | Retain unless concrete blocker |
| D-02 Job queue broker | Resolved: PostgreSQL queue | Retain unless measured limitation |
| D-03 Copernicus STAC endpoint | New endpoint configured; elsewhere still listed awaiting approval | Verify current config and live behaviour; update decision log |
| D-04 Authentication provider | OIDC-compatible provider not selected | Decide based on demonstrator exposure, roles and security requirements |
| D-05 Data feasibility | Sentinel-2 discovery confirmed; Landsat/cross-sensor feasibility unresolved | Run full AOI, asset and raster feasibility benchmark |
| D-06 Git init and remote | Deferred by user | Ask before initializing or pushing; do not do it autonomously |
| Migration head | 0018 described, service table says 0016 | Inspect Alembic history and actual DB head |
| MinIO | Not started; Docker login needed | Decide local storage path and operational setup |
| TiTiler | Not started | Configure and verify tile access to generated COGs |
| E08 | Not started | Prioritize integration tests, demo investigation and CI |

---

# PART VIII — FLAGSHIP FELLOWSHIP DEMONSTRATOR

## 34. The same landscape, different ways of knowing

**Flagship investigation:** Bellandur Lake, Bengaluru.

This is a proposed demonstrator, not a claim of ecological validation or confirmed community collaboration.

### 34.1 Demonstration journey

#### 1. Observe
Discover and register real satellite observations from available providers.

Show:
- Source and collection.
- Acquisition date.
- Sensor/platform.
- AOI relevance.
- Asset availability.
- Exact evidence version.

#### 2. Interrogate
Inspect Sensor Passports, processing histories, data quality and comparison suitability.

Show:
- Native metadata and unknowns.
- Processing assumptions.
- Exact processing configuration.
- Provenance.
- Data masks and coverage.

#### 3. Expose blind spots
Identify:
- Where observations are missing.
- What sensors may not detect.
- What selected variables cannot establish.
- What time periods are not represented.
- What knowledge is absent from satellite evidence.

#### 4. Annotate
Add spatial, temporal and methodological annotations with epistemic status and exact context.

#### 5. Challenge
Ask whether vegetation indices are sufficient to understand the ecological condition of a wetland.

Do not claim NDVI establishes water quality, biodiversity or ecological health.

#### 6. Bring different perspectives together
Connect:
- Scientific evidence.
- Ecological context.
- Situated observations.
- Artistic or visual interpretations.

Do not treat these as interchangeable or force them into a single confidence ranking.

#### 7. Propose alternative observations
Identify what additional measurements, fieldwork, sensors, time windows or methods might address the blind spots.

#### 8. Review and govern
Preserve disagreement, apply consent, review contributions and document stewardship.

### 34.2 Demonstrator acceptance questions

A new participant should be able to understand:

- What the available sensors actually observed.
- What they could not observe.
- Which assumptions influenced the result.
- Where observations disagree.
- What knowledge is missing.
- Why alternative observations are needed.
- How different people can contribute.
- How consent and governance affect the use of their contributions.

### 34.3 Scientific honesty

The investigation must not claim ecological conclusions or field validation that the evidence does not support.

If a cross-sensor pair is unsuitable, explain why. If a field observation is synthetic, label it as synthetic. If a participant role is only planned, do not imply that a real person has contributed.

---

# PART IX — PRIORITISED ROADMAP

## 35. Recommended work sequence

The order below prioritises proving the challenge rather than adding more isolated modules.

### P0-A — Establish a verified baseline

**Goal:** Know what is actually working before changing the product.

Tasks:
- Inspect repository structure and project instructions.
- Inspect current database migration head.
- Inspect running services and Compose profiles.
- Run backend and worker tests.
- Run frontend type-check/build.
- Inspect the actual UI and all existing workflows.
- Identify unimplemented, broken and partially working screens.
- Verify E20/E21/E22/E23 claims against code and runtime.
- Reconcile D-03, D-05 and migration discrepancies.
- Create a verified implementation matrix.

Deliverable: current-state audit with evidence, not assumptions.

### P0-B — Scientific benchmark and data feasibility

**Goal:** Establish one defensible real-data workflow.

Tasks:
- Validate Sentinel-2 assets and raster processing.
- Discover Landsat candidates over the same AOI/time window.
- Verify asset access and formats.
- Validate scale/offset, masks, CRS, nodata and band selection.
- Compute AOI valid coverage.
- Independently check derived values.
- Record exact processing and source versions.
- Decide whether a cross-sensor comparison is scientifically suitable.

Deliverable: reproducible Bellandur benchmark and explicit limitations.

### P0-C — Redesign the investigation overview

**Goal:** Make the application read as one observatory rather than a collection of module tabs.

Tasks:
- Establish a question-led overview.
- Show evidence, blind spots, comparisons and interpretations in context.
- Provide meaningful next actions.
- Reduce peer-level tab clutter.
- Keep technical workflows accessible without overwhelming non-specialists.

Deliverable: revised investigation information architecture and first implemented overview.

### P0-D — Build the Blind Spot Explorer

**Goal:** Make the challenge's central concept discoverable and actionable.

Tasks:
- Define blind-spot types and origins.
- Surface coverage/time/data limitations where evidence supports them.
- Connect blind spots to evidence versions, claims, annotations and proposals.
- Show why each blind spot exists.
- Distinguish system-derived, participant-reported and inferred limitations.
- Link alternative observations to the limitation they address.
- Avoid implying that no recorded limitation means no blind spots exist.

Deliverable: working blind-spot investigation journey.

### P0-E — Operationalise map and comparison experience

**Goal:** Make spatial evidence and valid comparison inspectable.

Tasks:
- Start/configure MinIO if needed.
- Start/configure TiTiler.
- Verify COG access from the TiTiler container.
- Test raster layer rendering.
- Implement only scientifically justified comparison modes.
- Show AOI coverage and validity masks.
- Link map selections to evidence, blind spots and annotations.

Deliverable: operational map and comparison workflow.

### P1-A — Multi-perspective investigation

**Goal:** Prove that different forms of knowledge can interact.

Tasks:
- Create clearly labelled synthetic test contributions if no real participants are available.
- Link contributions to evidence, claims, blind spots and disagreements.
- Show challenges and responses.
- Demonstrate alternative questions and proposals.
- Design role-appropriate exploration and research experiences.

Deliverable: coherent multi-perspective Bellandur journey, with synthetic data clearly labelled.

### P1-B — Governance end-to-end

**Goal:** Demonstrate actual consent and withdrawal consequences.

Tasks:
- Verify role authorization.
- Test consent changes.
- Test review history.
- Test withdrawal decision paths.
- Trace governance dependencies.
- Test API, UI, tiles, exports, caches and AI retrieval paths as applicable.
- Record partial failures and containment status.

Deliverable: tested governance scenario and limitations report.

### P1-C — Interoperability profile

**Goal:** Demonstrate BSO as a connector to existing infrastructures.

Tasks:
- Define BSO observation/evidence profile.
- Map source metadata to STAC and relevant standards.
- Preserve source-specific metadata and provenance.
- Demonstrate one investigation using more than one provider.
- Document provider failure and source-version behaviour.

Deliverable: concise interoperability profile and working cross-provider demonstration.

### P1-D — Fellowship collaboration and stewardship plan

**Goal:** Show how the observatory can develop with relevant participants and remain maintainable.

Tasks:
- Identify potential participant groups and partners.
- Plan first-quarter discussions.
- Identify collective decisions.
- Define consent and stewardship responsibilities.
- Estimate operational and maintenance requirements.
- Document what is proposed versus already agreed.

Deliverable: realistic collaboration and sustainability plan.

### P2 — Further enhancements

Potential later work:
- Free-draw polygon annotations.
- Additional providers and environmental datasets.
- More advanced comparison visualisations.
- Carefully scoped AI assistance.
- Federated contribution workflows.
- Richer export and publication workflows.
- Additional standards mappings.

Do not let these distract from proving the core demonstrator.

## 36. Prioritisation principles

When deciding whether to build a feature, ask:

1. Does it help demonstrate a specific part of the LAS challenge?
2. Does it improve scientific validity or expose a limitation?
3. Does it connect existing capabilities into a coherent journey?
4. Is it needed for the Bellandur demonstrator?
5. Can it be delivered without unnecessary infrastructure?
6. Can we test it with evidence and clear acceptance criteria?
7. Does it introduce governance, privacy or maintenance obligations?

Prefer one complete, honest, reproducible journey over many partially connected features.

---

# PART X — ACCEPTANCE CRITERIA

## 37. Product-level acceptance criteria

The demonstrator should not be considered complete merely because all tabs render.

### Investigation and discovery
- A participant can create/open an investigation and understand its question, AOI and scope.
- Observations from available providers can be discovered and registered.
- Source identity and exact evidence versions remain traceable.
- Missing or unavailable metadata is represented honestly.

### Sensor and processing
- Sensor information is understandable to both specialist and non-specialist users.
- Processing configuration and outputs are reproducible.
- Real-data processing is validated against independent checks.
- Unknown and invalid data are not rendered as valid measurements.

### Comparison
- A comparison has an explicit research purpose.
- Compatibility dimensions are visible.
- Unsuitable comparisons can be recorded and explained.
- Coverage and masks are visible where available.
- Difference visualisation is not presented as proof of ecological change.
- Exact input versions and processing lineage are retained.

### Blind spots
- Participants can discover and record limitations.
- The interface explains why the limitation exists.
- Limitations link to relevant evidence, claims and proposals.
- Absence of a record is not represented as proof that no limitation exists.
- System-suggested and participant-reported limitations are distinguished.
- Alternative observation proposals can reference the limitation.

### Annotations
- Spatial and temporal context is retained.
- Annotations are visible in the map or a clear spatial/temporal representation.
- Epistemic class is shown without implying a quality ranking.
- Evidence-version relationships are preserved.

### Multiple perspectives
- Contributions can be linked to claims, evidence, limitations and disagreements.
- Different epistemic classes remain distinguishable.
- Participants can challenge and contextualise existing claims.
- Speculative contributions are not automatically rejected.
- Synthetic demonstration contributions are labelled as such.

### Governance
- Consent choices are explicit and enforced.
- Review history is append-only.
- Rejected content is not silently erased from review history.
- Withdrawal decisions have observable downstream consequences.
- Restricted content is not exposed through maps, tiles, exports or other data paths.
- Steward decisions and partial containment are auditable.

### Accessibility and usability
- A non-specialist can understand the investigation's purpose and next action.
- A specialist can inspect technical details.
- Map information has an accessible textual alternative.
- Colour is not the only way to convey meaning.
- Empty, loading, error, partial and restricted states are useful and truthful.

## 38. Fellowship demonstration release gate

Do not call the demonstrator ready until:

1. The actual running application has been tested.
2. The scientific benchmark is reproducible.
3. The main Bellandur journey works end to end.
4. The blind-spot experience is central and actionable.
5. Comparison validity and limitations are communicated.
6. At least one multi-perspective workflow is demonstrated honestly.
7. Governance consequences are tested.
8. Data sources, provenance and limitations are documented.
9. Operational dependencies are reproducible.
10. All synthetic, planned and unvalidated elements are clearly labelled.

---

act as a principal product architect, scientific software reviewer, geospatial engineer, product designer and senior implementation engineer.

The task is not to start a fresh implementation. The task is to inspect the actual BSO repository, compare it with this blueprint and the existing project documentation, establish what is truly complete, propose a sequenced plan and then resume work from the highest-value next step.

### Mandatory working rules

- Inspect the actual repository and current running application.
- Read the project's `CLAUDE.md`, README, architecture documents, design docs, security docs, database docs, QA specification and relevant research notes.
- Treat this blueprint as consolidated product direction, not a replacement for detailed technical source documents.
- Do not assume the supplied project state is still current.
- Do not rebuild completed modules without identifying a defect or missing requirement.
- Do not modify code during the initial audit and planning stage.
- Do not run destructive database, migration, Git or infrastructure commands without checking impact.
- Do not initialize Git or create/push a remote; D-06 is explicitly deferred by the owner.
- Do not claim live-data, scientific, UI or governance tests passed unless actually executed.
- Do not invent real collaborators, field observations, ecological conclusions or partner commitments.
- Clearly label synthetic demonstration data.
- Keep the existing modular-monolith architecture unless a concrete issue justifies change.
- Separate product design changes, frontend implementation, backend changes and research/validation tasks.
- Prefer small, testable increments.
- Preserve existing APIs and domain invariants.
- Record decisions and update project state documentation as work progresses.
- Ask the owner before irreversible actions or decisions requiring their approval.

## 40. Required first phase: repository and product audit

Before coding:

1. Establish repository root and inspect directory structure.
2. Read project-level instructions and existing architecture/design/security documents.
3. Inspect actual migrations and current database head.
4. Inspect Docker Compose services and running profiles.
5. Inspect API routers, domain models, worker modules and frontend routes/components.
6. Run current backend, worker and frontend checks where safe.
7. Inspect the actual running UI and exercise workflows.
8. Verify E20–E23 in code and runtime.
9. Reconcile all state discrepancies listed in this blueprint.
10. Map each challenge requirement to actual implementation and evidence.

Produce:
- Verified current-state report.
- Implemented / partially implemented / missing matrix.
- Scientific validation gap report.
- UI/UX findings with screenshots or reproducible steps where possible.
- Security/governance risks.
- Architecture and migration discrepancies.
- Prioritised remediation list.

Do not modify code during this phase.

## 41. Required second phase: plan the next implementation

Based on the audit, propose a practical plan with:

- Work item and rationale.
- User problem.
- Challenge requirement addressed.
- Existing components/APIs to reuse.
- Required backend changes.
- Required frontend changes.
- Data/scientific dependencies.
- Security and governance implications.
- Acceptance criteria.
- Tests required.
- Risks and dependencies.
- Estimated relative effort: S/M/L.
- Priority: P0/P1/P2.

The plan must distinguish:
- Work that can start immediately.
- Work blocked by real-data feasibility.
- Work blocked by infrastructure.
- Work requiring product-owner decision.
- Work requiring external collaborators or field validation.

Do not turn every idea in this blueprint into an implementation ticket. Choose the smallest coherent sequence that proves the challenge.

## 42. Required third phase: resume implementation

After presenting the audit and plan, recommend the single best next implementation slice.

Unless the audit reveals a critical blocker, the likely sequence is:

1. Verified baseline and integration/demo readiness.
2. Scientific Bellandur data benchmark.
3. Investigation overview redesign.
4. Blind Spot Explorer.
5. Operational map and comparison workflow.
6. Multi-perspective contribution journey.
7. Governance end-to-end validation.
8. Interoperability profile and stewardship plan.

Do not blindly follow this order if repository evidence demonstrates a dependency or a more urgent blocker. Explain any change.

Once the owner approves the plan or asks Claude to proceed, implement one vertical slice at a time:
- Inspect relevant code.
- State the intended change.
- Implement the smallest complete slice.
- Add/update tests.
- Run tests and type checks.
- Exercise the UI.
- Record evidence and limitations.
- Update project state and decision log.
- Continue to the next slice.

Do not report a feature complete merely because code was written these should be recorded in PROJECT_STATE.md.

---
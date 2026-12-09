# M03–M07 batch approval (owner, 2026-12-08)

**Status: active.** Received in the owner's message of 2026-12-08 and stored verbatim below, so a
new session or a compacted context does not need it repeated. Decision-log entry: D-B-0.

How a session applies it:
- Scope: remaining M01/M02 foundation engineering, then M03 → M04 → M05 → M06 → M07. Not M08+, not M15.
- No per-slice or per-module approval. Do not stop after a plan or a module (§2, §12).
- Stop only for the reasons in §14. A blocker on one capability is recorded and independent work continues.
- No push, no deployment. Remote CI stays pending. Auth0 tenant, Docker-cache cleanup and secret rotation are owner actions (§4).
- Final deliverable: `docs/implementation/M03_M07_OBSERVATION_REPORT.md` (§15).

---

# BSO — Continuous implementation approval: Foundation closure → M03–M07

Apply /100x where available, together with the existing repository instructions, graphify, ponytail and relevant implementation and verification skills.

I approve continuous engineering execution through M07.

Persist this approval in:

docs/implementation/M03_M07_BATCH_APPROVAL.md

Update PROJECT_STATE.md, SESSION_HANDOFF.md and DECISION_LOG.md so that future sessions recognize this approval without requiring me to repeat it.

## 1. Complete the current foundation work

Finish the currently running storage integration checks and backup/restore drill.

Do not interrupt successful ongoing verification merely to start a new module.

Complete the following:

- Real MinIO storage verification.
- Worker overwrite protection and object versioning.
- Backup and restore verification.
- Recovery and withdrawal reconciliation safeguards.
- Independent review findings.
- Remaining M01/M02 engineering acceptance criteria.
- Final clean-checkout CI at the actual final implementation HEAD.

Record actual test evidence and commit the verified changes locally.

If the current real NDVI job times out because of upstream download speed, distinguish an external transfer bottleneck from a processing or worker correctness defect.

Investigate whether whole-scene downloads are necessary. Consider bounded COG window access, HTTP range requests, source staging and other approved approaches during M04/M05.

Do not repeatedly download hundreds of megabytes merely to retry an unchanged failing workflow.

Do not simply increase the worker timeout or resource limits without investigating the cause.

A failed external provider transfer does not justify marking scientific processing as verified.

Once the foundation reaches a safe checkpoint, continue directly into M03.

## 2. Batch approval

You are authorized to plan, implement, test, critically review, fix confirmed defects and make local commits for:

- Remaining M01/M02 foundation engineering.
- M03 — Place exploration and guest handoff.
- M04 — Observation discovery and Sensor Passport.
- M05 — Scientific comparison and processing.
- M06 — Blind Spot Explorer.
- M07 — Questions and Many Ways of Knowing.

This approval supersedes routine per-slice and per-module approval requirements for the specified scope.

Do not stop after presenting a plan.

Do not stop after completing an individual module.

Do not ask me whether to continue to the next dependency-ready slice.

Continue until all engineering requirements through M07 have been addressed, or a genuine blocker prevents further safe progress.

Use the full existing module Definition of Done as the completion contract.

## 3. Sources of truth

Use the existing:

- CLAUDE.md
- MASTER_IMPLEMENTATION_GUIDE.md
- MASTER_PROMPT_ORIGINAL.md
- PROJECT_STATE.md
- SESSION_HANDOFF.md
- DECISION_LOG.md
- architecture_index.md
- ROADMAP.md
- BSO_Module_Definition_of_Done.md
- Accepted ADRs
- API contracts
- Component traceability files
- Original mockups
- Interactive product prototype
- Updated architecture dossier

Use the architecture index to retrieve only relevant sections.

Do not repeat the entire M00 audit or continuously reload the master prompt.

The actual repository and executed verification results determine current implementation status.

The approved architecture determines the intended implementation direction.

The original product mockups and interactive prototype determine the intended user experience.

## 4. Outstanding owner decisions

Handle the current outstanding decisions as follows.

### Auth0

Auth0 is approved as the initial OIDC provider, using Google and GitHub social login through the provider-independent BFF architecture.

Complete everything that can be implemented and verified using the existing test issuer.

Real Auth0 tenant configuration remains an owner action.

Do not block M03–M07 engineering while waiting for my tenant credentials.

Keep production authentication activation and real participant release blocked until integration is verified.

### GitHub CI

Continue using clean-checkout local CI verification.

Remote GitHub Actions remains pending my authorized push.

Do not claim remote CI success.

### Docker cache and credentials

Keep the identified Docker build-cache exposure and secret-rotation requirements tracked as owner security actions.

Do not access, print, rotate or modify my personal credentials.

Do not perform blanket Docker pruning.

### Scientific validation

Implement scientifically documented methods using versioned, provisional method profiles.

Independent domain-expert validation remains a release condition.

Do not fabricate scientific approval.

### Community governance

Use conservative technical defaults.

Real participant consent policies, ethics, reviewer appointments and community governance decisions remain collaborative fellowship activities.

Do not treat these as reasons to halt unrelated engineering.

## 5. M03 — Place exploration and guest handoff

Implement the complete M03 engineering Definition of Done.

Focus on:

- Place search and discovery.
- Accessible map interaction.
- Canonical AOI selection.
- Coordinate and bounding-box entry.
- Server-side geometry validation.
- Discovery versus quantitative analysis boundaries.
- Guest exploration.
- Secure guest-to-authenticated session handoff.
- Explicit investigation persistence.
- Request cancellation.
- Stale response suppression.
- Safe shared-device behavior.

Reuse the existing admission and authorization infrastructure.

Do not place private geometries or sensitive session state in URLs.

Retain the original Living Atlas visual design.

The server is the authoritative validation boundary.

Do not let the absence of a configured Auth0 tenant prevent testing the handoff using the existing identity seam.

## 6. M04 — Observation discovery and Sensor Passport

Implement the complete M04 engineering Definition of Done.

Evaluate Earth Search as the primary initial Sentinel-2 source and retain the Copernicus adapter.

Prioritize a working authorized public-data pathway that does not require additional Copernicus credentials.

Implement:

- Provider-specific discovery adapters.
- Bounded catalogue search.
- Pagination and search completeness.
- Observation and acquisition identity.
- Provider product identity.
- Immutable evidence versions.
- Source metadata snapshots.
- Sensor Passport.
- Asset registration and authorization.
- Controlled source imagery delivery.
- Genuine observation previews.
- Source provenance and integrity.
- Explicit provider availability states.

Distinguish a physical acquisition from its different catalogue and product representations.

Do not count duplicate representations as independent observations.

### Raster access efficiency

Research and evaluate the existing supported approaches for:

- Full-scene download.
- COG HTTP range access.
- AOI-specific window reads.
- Approved asset staging.
- Reusable staged assets.
- Bounded caching.

Use current primary provider and GDAL/Rasterio documentation.

Measure representative transfer sizes, processing duration and peak memory.

Select the simplest approach that is scientifically correct, secure and compatible with our existing internal raster-delivery architecture.

Do not allow arbitrary upstream URLs or unrestricted network access to TiTiler or processing children.

Keep SSRF controls, redirect validation, approved origins, network isolation and byte budgets intact.

Document actual trade-offs rather than introducing another infrastructure service prematurely.

## 7. M05 — Scientific comparison and processing

Implement the complete M05 engineering Definition of Done.

Establish the first verified real Sentinel-2 processing journey.

Address:

- AOI-aware experiment creation.
- The existing frontend form submitting no AOI.
- The existing two-input request to a single-input NDVI operation.
- Versioned scientific operation contracts.
- Asset-specific calibration.
- Scale and offset handling.
- Provider-specific normalization.
- Nodata handling.
- Cloud and quality masks.
- Categorical mask resampling.
- Grid alignment.
- Common validity masks.
- Comparison compatibility.
- Area-weighted statistics.
- Reproducible processing provenance.
- Authorized derived raster delivery.

Prevent double calibration.

Do not assume the same radiometric transformation applies to every provider representation.

Do not calculate quantitative differences between incompatible observable properties.

Preserve visual-only comparisons where appropriate.

### Scientific classification

Distinguish:

- Original measurements.
- Computed scientific products.
- Inferred claims.
- Situated knowledge.
- Speculation.

Evaluate whether the current evidence kind, epistemic class, derivation and validation fields adequately represent these distinctions.

Avoid unnecessary schema changes.

Every unvalidated computed product must remain explicitly identifiable as such.

### Resource budgets

Reconcile the original quantitative analysis target of approximately 25 km² and 250,000 cells with the current 50-million-pixel infrastructure ceiling.

Keep separate:

- Discovery limits.
- Method-specific scientific analysis limits.
- Infrastructure execution limits.

Use conservative, configurable product limits until measured benchmarks justify expansion.

### User experience

Implement the original Comparison Studio and Many Eyes Lens features, including supported:

- Synchronized views.
- Layer selection.
- Observation selection.
- Independent legends.
- Comparison controls.
- Opacity.
- Pixel inspection.
- Area summaries.
- Compatibility assessment.
- Method details.
- Provenance.
- Limitations.

Do not reduce the experience to a generic NDVI dashboard.

## 8. M06 — Blind Spot Explorer

This is a core differentiating capability of BSO.

Implement deterministic assessment before optional AI assistance.

Keep the following assessment mechanisms distinct.

### Spatial missingness

Implement the six mutually exclusive categories:

- Outside observation footprint.
- Nodata.
- Obscured.
- Invalid for the selected method.
- Valid for the selected method.
- Unknown.

Define classification precedence.

Use an appropriate spatial denominator.

Verify area closure and prevent double counting.

Preserve exact input versions, geometry, grid, method and mask policy.

### Temporal availability

Distinguish:

- Available acquisitions.
- Unusable observations.
- Missing observation opportunities.
- Incomplete catalogue searches.
- Provider failures.
- Question-specific temporal gaps.

Do not interpret incomplete search results as confirmed absence.

### Detectability

Distinguish nominal grid spacing from effective resolution.

Represent mixed pixels, spatial support, contrast and sensor limitations.

Do not invent detection probabilities or claim that every sub-pixel object is completely invisible.

### Capability limitations

Assess whether the selected observation method can measure the property relevant to the user's question.

Do not represent surface imagery or NDVI as direct measurement of every ecological or environmental condition.

### Human-identified limitations

Preserve the ability for participants to identify blind spots outside the deterministic system's knowledge.

Keep original contributions, scope, evidence references and epistemic distinctions.

### Missing Map

Implement the original Missing Map and Blind Spot Explorer experiences.

Provide accessible visual and textual representations of the assessment, its rationale, assumptions and unknowns.

Do not imply that the assessment identifies every possible blind spot.

## 9. M07 — Questions and Many Ways of Knowing

Implement the complete M07 engineering Definition of Done.

Build the deterministic capability registry and recommendation mechanism before AI.

### Capability registry

Represent:

- Observable properties.
- Sensors and observation methods.
- Measurement mechanisms.
- Spatial and temporal support.
- Preconditions.
- Limitations.
- Supported inference.
- Unsupported inference.
- Evidence requirements.
- References.
- Availability.
- Validation status.

Reuse appropriate existing standards and vocabularies.

Do not invent an unnecessarily broad ontology.

### Question Lab

Allow a person to express an unanswered question without requiring scientific credentials or an existing dataset.

Preserve their original wording.

Support optional structured requirements relating to place, time, observable property, scale and missing evidence.

### Deterministic recommendations

Use the question requirements, capability registry, authorized evidence and blind spot assessments to suggest complementary observation methods.

Distinguish:

- Existing authorized evidence.
- Potentially relevant available datasets.
- Complementary observation methods.
- Evidence that would require fieldwork.
- Opportunities for future collaboration.
- Unsupported or unresolved questions.

Do not invent available sensors, datasets, collaborators, surveys or scientific conclusions.

### Multiple ways of knowing

Preserve the intended scientific, ecological, creative and situated perspectives.

Do not force artistic inquiry or lived experience into scientific measurement categories.

Support the original Many Ways of Knowing and Question Lab product experiences.

The entire M07 workflow must operate without an LLM.

Do not implement M15 during this batch.

## 10. Product quality and feature preservation

Maintain the original Living Atlas visual identity and full intended product features.

Use COMPONENT_TRACEABILITY.csv and ORIGINAL_FEATURE_TRACEABILITY.csv.

Do not replace the product with a simplified admin dashboard.

Do not silently remove a feature because its implementation is difficult.

Represent temporarily unavailable features honestly.

Inspect relevant original mockups and prototype screens during implementation.

Use the available design and browser-testing skills.

Verify desktop, mobile, keyboard-accessible and non-visual workflows where applicable.

No synthetic or unrelated imagery may be presented as real observations.

## 11. Integrated M03–M07 journey

Before closing this batch, verify an integrated investigation using actual application components.

The user should be able to:

1. Explore a place without signing in.
2. Select a broad discovery region.
3. Refine to an eligible analysis AOI.
4. Discover genuine Sentinel-2 observations.
5. Inspect the Sensor Passport.
6. View authorized source imagery.
7. Select compatible observations.
8. Persist an investigation using verified test authentication.
9. Execute supported scientific processing through the real worker.
10. Inspect the resulting raster and provenance.
11. Understand spatial, temporal and capability blind spots.
12. Ask an unanswered question.
13. Discover complementary observation methods.

Use actual APIs, PostgreSQL/PostGIS, the worker, object storage and internal TiTiler.

Use deterministic fixtures where necessary for repeatable verification.

Keep fixture-based verification separate from live public-data verification.

A successful synthetic processing job is not evidence that real Sentinel-2 processing works.

Do not describe a public-data demonstration as a community-approved pilot.

## 12. Continuous execution workflow

For each coherent implementation slice:

Inspect → Plan → Implement → Test → Independent review → Fix → Reverify → Commit → Document → Continue.

Routine implementation approval has already been granted.

Do not pause for confirmation after each plan or module.

Keep commits small, coherent and recoverable.

Use independent review selectively for high-risk scientific, security and architectural changes.

Avoid repeatedly reviewing unchanged code.

Maintain the lint/type ratchet and existing CI protections.

Do not reset baselines to hide regressions.

Run full clean-checkout local CI at meaningful integration checkpoints and final HEAD.

Record actual commands, results, test counts and commit hashes.

## 13. Context and session management

Maintain:

- PROJECT_STATE.md
- SESSION_HANDOFF.md
- DECISION_LOG.md
- architecture_index.md
- Relevant ADRs.
- Module and slice reports.
- M03_M07_BATCH_APPROVAL.md.

After every verified slice, update the active module, current HEAD, completed work, test evidence, unresolved risks and exact next action.

Before context compaction, persist sufficient information for another session to resume efficiently.

Use targeted source retrieval, graphify and relevant skills.

Avoid repeatedly loading the full architecture HTML, embedded images or entire research corpus.

Optimize for verified engineering progress per token.

Do not sacrifice scientific or security verification for token efficiency.

## 14. When to stop

Stop for my input only if:

- A material architectural decision contradicts an accepted ADR.
- An irreversible or destructive operation is required.
- New paid infrastructure or external service commitments are required.
- Real credentials or participant data are required.
- A critical security or scientific correctness issue cannot be safely contained.
- A decision requires genuine scientific, ethical or community authority.
- Remote publication or deployment is required.

If a blocker affects only one capability, record it and continue independent dependency-ready work.

Do not stop merely because Auth0 tenant setup, remote GitHub CI or collaborative validation is pending.

Do not push or deploy.

## 15. Final deliverables

At the end of this batch, create:

docs/implementation/M03_M07_OBSERVATION_REPORT.md

Include:

- Final foundation closure assessment.
- M01/M02 remaining conditions.
- M03–M07 implementation status.
- Module-wise Definition of Done mapping.
- Original product component coverage.
- Commit hashes.
- API and database changes.
- Actual provider integration results.
- Real Sentinel-2 processing evidence.
- Calibration and masking methodology.
- Comparison compatibility rules.
- Blind spot algorithms.
- Capability registry and recommendation methodology.
- Resource and transfer benchmarks.
- Security and privacy verification.
- Browser verification and design evidence.
- Final clean-checkout CI results.
- Remaining scientific and collaborative decisions.
- Known limitations.
- Readiness for M08–M09.

Keep engineering, scientific, security, participant, governance and release status separate.

Do not mark any module complete without evidence.

Do not begin M08 or later modules during this batch.

## 16. Begin immediately

Finish the current foundation verification safely.

Then proceed through M03, M04, M05, M06 and M07 without requesting further routine approval.

Persist this batch approval so that context compaction or a new session does not interrupt the authorized implementation sequence.

The goal is a functioning, scientifically defensible and integrated observation experience—not a collection of disconnected APIs, screens or mocked demonstrations.

## 17. Amendment, 2026-12-09: vertical-slice product delivery (D-VS-1)

The owner amended this batch. Backend and UI are delivered together in every user-facing slice (MASTER_IMPLEMENTATION_GUIDE G17; DoD "All modules with user-facing functionality"). Scope added to this batch:
- Audit Screens 01, 02, 03 and 03a against the original designs, in `COMPONENT_TRACEABILITY.csv`.
- Complete Screen 02 (Map and Area Selection). Keep the draggable box. Add touch and keyboard/non-drag alternatives, resizing if the design needs it, coordinate entry, explicit confirmation, and the transition to the Place Observatory.
- Make Screen 03 (Place Observatory) the integrated product experience, directly reachable.
- Implement Screen 03a (Comparison Studio / Many Eyes Lens), entered from the Place Observatory, reusing the M05 processing and compatibility APIs.
- Deliver M06 (Blind Spot Explorer) and M07 (Many Ways of Knowing, Question Lab) as backend plus UI.
- Update the final observation report.

Still excluded: push, deployment, real participant data, M08+. No routine approval requests.

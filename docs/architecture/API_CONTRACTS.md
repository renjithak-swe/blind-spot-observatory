# API and data contracts v2

Base `/api/v1`. This is the target contract, not an OpenAPI export or assertion of implementation. `E` observed route family in pinned repo; `X` extends/changes observed contract (compatibility adapter or new path until migration); `N` proposed. Existing API contract and actual code take precedence until an ADR migrates them. Every endpoint must call centralized policy and admission service where applicable; no role inferred from body. IDs opaque UUID/short-lived handles, exact evidence version references, UTC ISO-8601 with time precision when approximate. Geometry RFC 7946 lon/lat, SRID4326, validated server-side. Return `data_mode: live|fixture`, trace_id, scope and as_of; never allow fixture writes into live DB. API never returns internal COG credentials, raw sensitive geometry to unauthorized actors or hidden counts. Auth session cookie + CSRF for protected writes, `If-Match` or `expected_revision` for mutable drafts, `Idempotency-Key` for create/job/submit/join. Key is actor+operation+scope, same key with changed canonical payload ->409. Cursor opaque bound to scope, filter, order and disclosure epoch; expired/changed -> restart, not reveal inaccessible rows. Default page 20 max 100. Non-public and withdrawable responses `private,no-store`; public immutable EO tile only may cache per policy. Hidden resource returns same 404 as absent. Error envelope and quotas in ARCHITECTURE §4/9.

## 1. Endpoint catalogue (component operation IDs)

| ID/status | Method and path | Request → response contract | Authority & validation |
|---|---|---|---|
| GE1 N | GET `/places/search?q=&locale=&cursor=` | query 1–120 chars, locale → places `{id,label,geometry_kind,bbox?,source,attribution}`, search status | guest/session quota; explicit submit; no autocomplete for public Nominatim; never proxy arbitrary address URLs |
| AO1 N | POST `/aoi/validate` | geometry or preset/radius/coordinate inputs → canonical geometry/hash/version, geodesic m², span, discovery eligibility, analytical eligibility/reasons | guest; geometry bounds, no silent repair; no permanent save |
| ES1 N | POST `/auth/handoffs` | explicit context + intended local task + consent to transfer → one-time opaque handoff + expires_at | browser-bound anonymous session + CSRF, 128 KiB, 15m; no geometry URL |
| ES2 N | GET `/auth/start`, GET `/auth/callback` | opaque state/code only → secure session, redirect to allowed local task; claim handoff once | OIDC PKCE/nonce/issuer, rotate cookie; no auto-save |
| ES3 N | DELETE `/auth/handoffs/{id}`, POST `/auth/logout` | opaque ID/session → 204 | browser/session ownership, clear transient state |
| ME1 N | GET `/me`, PATCH `/me/profile` | no request or optional perspectives/locale → actor/capabilities/profile | authenticated; no permission from profile fields |
| IV1 X | POST `/investigations/with-aoi` (new atomic route) | title, slug?, original question?, validated geometry, scope → investigation_id, aoi_version_id, owner, revision | actor; existing POST `/investigations` and `/investigations/{id}/aoi` retained until migration; atomic new save |
| IV2 X | GET `/investigations/{id}` | opaque id → authorized scope summary, AOI projection, question IDs, allowed actions | public/authorized; no private draft by default |
| OB1 X | POST `/observations/search` (new aggregator) | AOI or authorized AOI version, interval, source filters, cursor → candidate handles, exact source statuses, completeness | guest quota, primary only P0; existing `/discovery/search` single provider remains internal/compatibility; validate before fetch |
| OB2 N | GET `/observations/{candidate}/passport` | handle → field value/status/source, product/acquisition and metadata | candidate scope & TTL; no asset secrets |
| OB3 N | GET `/tiles/{render_id}/{z}/{x}/{y}.png` | opaque handle and bounded xyz → image/png or typed failure | authorize before cache, approved fixed style and asset, private no-store; no url/expression param |
| OB4 N | POST `/observations/availability` | AOI/time/source/run ids → ordered acquisition records and retrieval status, interval scope | guest; no fabricated completeness; explicit unconfigured/failed/truncated |
| EV1 E/X | POST `/investigations/{id}/evidence` | provider/collection/provider_item_id, optional notes; target candidate handle/snapshot check → evidence_id, evidence_version_id, version_number, was_new_version | contributor member; re-fetch verify identity, immutable version and scope |
| EV2 E/X | GET `/evidence-versions/{vid}`, `/evidence-versions/{vid}/sensor-passport`, `/provenance/evidence-version/{vid}` | exact version → eligible asset handles, source, calibrated representation, passport and derivation | scoped/public projection; no canonical secret href in response |
| JB0 N | POST `/analysis/estimate` | AOI version or geometry, operation profile, input handles/versions, parameters → eligibility, reason codes, cells, estimated bytes, quota/policy | guest can estimate only, not compute; reject before asset reads; estimate not authority |
| JB1 E/X | POST `/processing-experiments`, POST `/processing-experiments/{id}/jobs` | existing operation/version, parameters, inputs, aoi_version_id + target compatibility_id; job idempotency → experiment_id, config_hash, job_id/status | owner/member, server revalidates quota & compatibility transaction, 202 job; guest denied |
| JB2 E/X | GET `/processing-jobs/{id}`, GET `/processing-experiments/{id}/manifest`; POST `/processing-jobs/{id}/cancel` (new) | authorized job/attempt states/error, eligible outputs and immutable manifest or cancel request | scoped; no output until fenced commit, cancellation owner only, explicit suitability |
| CP0 N | POST `/comparison-assessments/evaluate` | purpose, exact inputs (or candidate handles preliminary), AOI, requested mode → decision, dimensions, reasons, profile version, allowed operations | guest preliminary visual; quantitative registered evidence, server-only suitability |
| CP2 E/X | POST `/comparison-assessments/{id}/disagreements`, GET same | interpretation, verified metric refs, rationale → attributed potential difference | actor member; no client metrics treated as computed facts |
| BL1 N | POST `/investigations/{id}/limitation-assessments` | AOI version, evidence versions, assessment kind, question requirement?, profile version → run/job id, 202 or computed metadata-only result | member; same budget as processing; guest no new raster job |
| BL2 E/X | GET `/investigations/{id}/limitations`, GET `/limitations/{id}`; GET `/limitation-assessments/{run}` (new) | exact run, reason, method, origin, status, affected m²/fraction, denominator, mask handle, refs | scoped/public; not assessed -> null values; no guess |
| BL3 E/X | POST `/limitations`, POST `/limitations/{id}/evidence-links` | attributed explanation, scope, reason category, refs → limitation and link IDs | member; human origin forced, no computed flag from client |
| Q1 N | POST `/investigations/{id}/questions` | original_text, optional origin/refs, accepted requirements, expected scope → question version/id, open state | member; draft/public via consent/review; guest transient |
| Q2 X | GET `/investigations/{id}/questions`, GET `/questions/{id}` (new) | scoped questions and exact version requirements, origin/status | public projection or scoped |
| Q3 N | GET `/questions/search?q=&investigation_id=&cursor=` | authorized text search → matches and reason | filter before counts; no private autocomplete |
| CT1 N | GET `/questions/{qid}/knowledge-pathways` or POST `/knowledge-pathways/preview` for transient question | question version/accepted property IDs → match type, actual evidence refs, potential methods, availability and limitations | rule registry, deterministic; guest preview has no save; AI optional |
| DR0 N | GET `/contribution-schemas/{pathway}` | community/scientific/creative/ecological/question → schema_version, fields, prompts and validation rules | guest; no role privilege; versioned schema |
| DR1 N | POST `/investigations/{id}/contribution-drafts` | pathway, question/target version refs, schema version → draft ID, revision | actor/member; private default |
| DR2 N | GET `/contribution-drafts/{id}` | owned draft original + structured data, consent state, assets, revision | owner/explicit collaborator; no public read |
| DR3 N | PATCH `/contribution-drafts/{id}` | expected_revision, typed patch (incl original), optional evidence refs → next revision/field errors | owner; schema validation, CAS, no write on stale |
| DR4 N | POST `/contributions/{id}/revisions` | prior version, revised original/structured, reason → new draft revision | owner; prior submitted version immutable, review invalidated |
| AN1 E/X | POST `/investigations/{id}/annotations` | annotation_type, epistemic class, description, optional geometry/time/evidence version → id | member; geometry policy, no exact public geometry |
| EC1 N | POST `/contribution-drafts/{id}/ecology-events` | record state, survey event/protocol/effort/target/taxon uncertainty/sensitivity → validated event refs | owner; non-detection requires targeted survey; absence not inferred |
| UP1 N | POST `/contribution-drafts/{id}/images` (multipart stream) | file, declared size/MIME/digest → upload id, state=quarantined | owner; image only <=10MiB, pixel/decoder/time caps; no arbitrary URLs or code |
| UP2 N | GET `/uploads/{id}`; DELETE `/uploads/{id}` | state queued/ready/rejected, sanitized opaque asset handle or reason | owner; never serve quarantine; delete unreferenced draft media |
| AR1 N | POST `/contribution-drafts/{id}/artifact-references` | versioned HTTPS link, type, optional checksum/license/title → ref ID, verification state | owner; no fetch/execute by default; external link disclosure review |
| AI1 N | POST `/ai/suggestions` | task enum, authorized scope IDs, locale, consent version, draft revision → structured suggestions, refs, caveats or abstain | explicit opt-in, policy, token/time quota; no direct writes or review |
| AI2 N | POST `/ai/suggestions/{id}/decision` | accepted/edited/rejected, expected draft revision, selected text → decision id; draft update separate | actor and recheck consent/version; original preserved |
| CN1 N | POST `/contribution-drafts/{id}/visibility-preview` | proposed consent (purposes/audiences/attribution/precision/reuse/AI/validity/policy) + expected draft revision → consent revision, approved projection preview/digest, blocked reasons | owner; default private/review; no publish here |
| CN2 E/X | POST `/contributions/{id}/consent` | expected consent version + new policy → new version, effective state, containment status | owner; narrowing denies in same transaction, widening requires review |
| SB1 N | POST `/contribution-drafts/{id}/submit` | expected draft revision, consent version, preview digest, idempotency → contribution_id, submitted_version_id, review_state | owner/member, allowed assets only, exact preview; no public default |
| PR1 E/X | GET `/investigations/{id}/proposals?question_id=&accepting=&cursor=` | authorized ideas, stage, declared needs and match reason | guest only eligible public ideas; browse no join |
| PR2 E/X | POST `/proposals`; PATCH `/proposals/{id}/draft` (new) | question/origin, method, scope, resources, ethics, needs, expected revision → draft/version | owner/member; existing create fields mapped; publication separate |
| PR3 E/X | GET `/proposals/{id}` | exact eligible revision, method, needs, stage, own participation state | public/scoped; no hidden membership count |
| PR4 N | POST `/proposals/{id}/participation-requests`; PATCH `/participation-requests/{id}` | requested role/offer/consent → pending; decision/withdraw → scoped state | actor; proposal accepting, unique pending; owner/scoped approver, no auto-enroll |
| PR5 N | POST `/proposals/{id}/comments`, `/revisions`, `/milestones` | text/rationale, expected version, findings refs → scoped immutable records | participant permission, consent, lifecycle validation |
| KN1 N | GET `/investigations/{id}/knowledge?question_id=&cursor=` | eligible nodes + edges, versions/type/status, cursor/as_of | policy registry public or scoped query; filter edges before pagination/count, max 100 nodes/200 edges |
| KN2 N | POST `/investigations/{id}/relationships` | source_node, target_node, relation_type, rationale → edge id/review state | member, endpoints same allowed scope; no automatic AI assertion |
| KN3 N | GET `/relationships/{id}`; POST `/relationships/{id}/challenges` | eligible edge + rationale; attributed challenge → new record | both endpoints visible; no forced consensus |
| RV1 X | GET `/me/review-tasks`, `/me/contributions` (new); GET `/contributions/{id}/reviews` | assigned/owned records and permitted review history, exact revision | owner/assignee; public summary separate; no role request |
| RV2 X | POST `/reviews/assignments` (new), POST `/contributions/{id}/reviews` | assignment + target version + outcome/rationale/checks/conflict → decision id | scoped steward assigns; assignee decides; no self-review or stale approval |
| RV3 N | POST `/reviews/{id}/dialogue`, `/appeals` | text/reason + target version → message/appeal | owner/assigned scope; independent appeal reviewer |
| RV4 X | PATCH `/contributions/{id}/status` | requested transition, review decision, expected revision → status + effective audience | authorized steward and policy; publication only if eligible; no override consent |
| RV5 X | POST `/contributions/{id}/withdrawal`; GET/PATCH `/withdrawals/{id}` | optional reason/expected version → blocked epoch, containment job/status; scoped decision | owner request immediately denies; steward cleanup decision, no reopening without explicit policy |
| GV1 N | GET `/governance/policies`, `/governance/policies/{version}` | public policy versions and accountable roles | public; no private reviewer details, distinguish proposed vs adopted |
| ST1 N | GET `/investigations/{id}/stories`, `/stories/{id}/versions/{v}` | eligible version, typed chapter blocks and refs, unresolved questions, revision history | publication gate checked including dependencies, 404 blocked |
| ST2 N | POST `/investigations/{id}/stories/drafts`; PATCH `/stories/{id}/draft` | typed blocks and refs, expected revision → draft/version/validation | authorized editor; no unsupported claims |
| ST3 N | POST `/stories/{id}/publish` | expected revision, approval ref, intended audience → published version or blocked reasons | authorized publisher, current policy & dependency closure atomically |
| AT1 N | GET `/atlas/inquiries?region=&q=&theme=&state=&cursor=` | eligible public generalized inquiry summaries + cursor, coverage/participation/inquiry state separate | public projection only; no private bbox count or global completeness |
| AT2 N | GET `/atlas/inquiries/{id}`; POST `/me/follows` (conditional) | public inquiry/story detail; explicit follow pref if enabled | no auto-follow; hidden 404; notifications opt-in |

## 2. Canonical types and illustrative examples
All identifiers below are placeholders, not real UUIDs. Actual Pydantic/OpenAPI implementation uses UUID validation, closed enums, no unknown write fields and appropriate required/nullable constraints. Use `data_mode` from server environment, not caller override. All JSON examples are fixture examples.

### AO1 / JB0: validation and analytical admission
```json
{"geometry":{"type":"Polygon","coordinates":[[[77.63,12.91],[77.64,12.91],[77.64,12.92],[77.63,12.92],[77.63,12.91]]]},"purpose":"DISCOVERY"}
```
```json
{"data_mode":"fixture","aoi_hash":"sha256:illustrative","geometry_version":"geo-v1","geodesic_area_m2":1200000,"discovery_eligible":true,"analysis_eligible":false,"reason_codes":["SIGN_IN_REQUIRED_FOR_ANALYSIS"],"policy_version":"admission-v1"}
```
Area is illustrative, not a calculation for those coordinates. JB0 must return all applicable reasons (e.g. AOI_TOO_LARGE, GRID_SPAN_EXCEEDED, PIXEL_BUDGET, CROSS_ZONE_UNSUPPORTED, CALIBRATION_UNKNOWN) without reading source pixels.

### OB1: multi-source-ready discovery without P0 fan-out
```json
{"aoi_version_id":"<optional-owned-aoi>","datetime":{"start":"2025-04-01T00:00:00Z","end":"2025-05-01T00:00:00Z"},"sources":["sentinel2_l2a"],"cursor":null,"max_items":20}
```
Guest supplies validated geometry instead of owned ID; exactly one required. Response:
```json
{"data_mode":"fixture","run_id":"<run>","items":[],"source_statuses":[{"source":"earth_search_s2_c1","state":"QUERY_FAILED","reason":"UPSTREAM_TIMEOUT","complete":false,"returned":0,"matched":null},{"source":"cdse_s2","state":"NOT_QUERIED_PRIMARY_POLICY","complete":false}],"next_cursor":null,"partial":true,"as_of":"2026-12-07T00:00:00Z"}
```
Candidate fields: handle, expiry, source identity, acquisition time, footprint projection, product family, reported scene cloud cover (nullable/status), native resolution (band-specific), preview handle or unavailable, metadata snapshot hash, source status. Group by verified acquisition key, never merge product representation. No canonical href in public payload. `NO_MATCHING_RECORDS` only when successful complete scoped query.

### CP0 and BL1/2: compatibility and deterministic assessment
```json
{"purpose":"PAIRED_NDVI_DIFFERENCE","inputs":[{"evidence_version_id":"<A>"},{"evidence_version_id":"<B>"}],"aoi_version_id":"<AOI>","requested_mode":"NUMERIC"}
```
```json
{"assessment_id":"<assessment>","decision":"INSUFFICIENT_METADATA","allowed_operations":["VISUAL_COMPARE"],"method_profile":"s2-ndvi-pair-v1","dimensions":[{"dimension":"CALIBRATION","state":"UNKNOWN","reason":"ASSET_OFFSET_UNVERIFIED"}],"quantitative_allowed":false}
```
For BL1 `{assessment_kind:"SPATIAL_QA", aoi_version_id, evidence_version_ids, method_profile}` -> run/job id; BL2 result:
```json
{"run_id":"<run>","status":"ASSESSED","origin":"DETERMINISTIC_ANALYSIS","method_profile":"s2-qa-v1","denominator_area_m2":1000000,"classes":[{"class":"OUTSIDE_FOOTPRINT","area_m2":50000},{"class":"NODATA","area_m2":20000},{"class":"OBSCURED","area_m2":200000},{"class":"INVALID_QA","area_m2":30000},{"class":"UNKNOWN","area_m2":50000},{"class":"VALID","area_m2":650000}],"mask_asset_handle":"<scoped>","native_qa_resolution_m":20,"analysis_grid_m":10,"area_method":"AOI_CELL_INTERSECTION_LAEA_V1","source_evidence_version_ids":["<version>"]}
```
Closure =1,000,000 m²; unknown status does not mean zero. If mask absent, entire covered part unknown or other deterministic classes as appropriate, no invented usable percentage. Separate status `NOT_ASSESSED` when no run.

### Manifest and evidence types
```json
{"manifest_id":"<id>","inputs":[{"evidence_version_id":"<v>","asset_digest":"sha256:<digest>","scale":0.0001,"offset":0,"calibration_source":"<verified representation metadata>"}],"grid":{"crs":"<native UTM>","affine":[10,0,0,0,-10,0],"native_qa_m":20},"mask_policy":"s2-qa-v1","aoi_version_id":"<aoi>","area_method":"laea-fractional-v1","operation_version":"<method>","environment_digest":"<container>","input_fingerprint":"<hash>","outputs":[{"asset_digest":"<hash>","statistic_refs":["<exact result>"]}],"replayability":"RETAINED_INPUTS","scientific_suitability":"CONDITIONAL"}
```
Scale/offset/affine examples not provider facts. All quantitative claims use exact validated result refs, not user-supplied metric JSON. Source field `{value, status: REPORTED|DERIVED|UNKNOWN|CONFLICTING|NOT_APPLICABLE, source_ref, method_version?}`. Evidence version is immutable; license/consent may block access.

### CT1: recommendation without AI authority
```json
{"question_id":"<q>","question_revision":2,"requirements":[{"property_id":"dissolved_oxygen","status":"ACCEPTED"}],"pathways":[{"method_id":"field_do_sampling","rule_version":"<approved-rule>","match_type":"POTENTIAL_METHOD","availability":"NOT_RETRIEVED","evidence_refs":[],"reason":"Target property not measured by selected optical product","limitations":["Requires suitable protocol and resources"]}]}
```
No evidence refs when none retrieved. `AVAILABLE` requires actual authorized source; `POTENTIAL_METHOD` is not availability. No numerical answerability score.

### DR3 discriminated payload, CN1 and SB1
```json
{"expected_revision":3,"patch":{"pathway":"community","original_text":"I noticed a different smell during walks.","observed_time":{"precision":"APPROXIMATE","label":"last week"},"firsthand":"YES","repetition":"UNKNOWN","location":{"precision":"GENERAL_AREA","label":"shoreline"},"attachment_ids":[]}}
```
Science: `target_evidence_version_ids, finding, methodology, limitations, artifact_reference_ids, measurement_context?`; creative: `medium, artist_statement, intended_context, rights, alt_text_or_transcript, artifact_reference_ids`; ecology: `record_type, state, survey_event?, taxon_id?, identification_uncertainty, sensitivity, original_notes`; question: `original_question, related_refs?, accepted_requirement_ids?`. Original content retained separately from structured candidate and any AI suggestion. Unknown allowed where domain permits. Non-detection requires targeted protocol, effort and time/area. All pathways use same draft/consent/review engine.
```json
{"expected_revision":4,"consent":{"permitted_audiences":["ASSIGNED_REVIEWERS"],"permitted_purposes":["CONTEXT_REVIEW"],"attribution_policy":"PSEUDONYM","spatial_precision_policy":"GENERAL_AREA","redistribution_allowed":false,"derivative_use_allowed":false,"ai_processing_allowed":false,"consent_text_version":"v2"}}
```
CN1 response includes exact projected content for each allowed audience and preview_digest; SB1 requires that digest/current revisions. Review outcome not publication permission. Hidden data never present in public serializer.

### AI1 / AI2
```json
{"task":"FOLLOW_UP_QUESTIONS","draft_id":"<owned>","expected_revision":4,"consent_version":"<explicit opt-in>","locale":"en"}
```
```json
{"status":"SUGGESTION","suggestions":[{"type":"QUESTION","text":"When did you first notice the change?","reason_code":"OBSERVATION_TIME_UNKNOWN","evidence_refs":[{"record_id":"<retrieval snapshot record>","version_id":"<exact>","field_path":"observed_time"}],"requires_human_approval":true}],"epistemic_status":"SUGGESTION"}
```
If AI disabled `status=UNAVAILABLE`, deterministic questionnaire remains. No model publication or claims. IDs/field paths checked against snapshot; semantic support requires additional restrictions/human review. Numeric values from deterministic templates only.

### Graph, story and withdrawal
Graph node contains `node_id,type,entity_version_id,label,epistemic_class,review_state,public_geometry?`, edge contains source/target IDs, relation, rationale, author attribution and review state; neither node nor edge emitted if not eligible. Story blocks typed `OBSERVATION|CLAIM|LIMITATION|PERSPECTIVE|QUESTION|PROPOSAL`, references exact node versions and manifest stats where quantitative, approved text, dependency refs. Story state separate from `disclosure_epoch`; no cached historical content bypass. Withdrawal response:
```json
{"withdrawal_id":"<id>","access_state":"BLOCKED","effective_at":"<UTC>","containment_state":"PENDING","message":"Controlled access has been blocked. Dependent publications are being checked."}
```
Do not tell user cleanup complete until verified. Protected asset reads via proxy every range; no presigned GET for restricted assets.

## 3. Compatibility / contract test rules
Pin source schemas, request aliases and legacy route signatures before migration. Existing demo auth token route deprecated only after OIDC replacement; no publicly exposed legacy bypass. Legacy create comparison currently accepts client suitability: remove write authority, map old request to server evaluation or reject. Legacy contribution/consent read and write paths enforce centralized policy before new projection release. Contract test: every component API ID resolves; every route has permission and error matrix; malformed fields and null/unknown tested; schema generated from implementation after acceptance, diff on CI. End-to-end test against fixture server, opt-in live smoke for source only. Do not mark endpoints implemented based on this specification.

## v2.1 supplementary target operations for original mockup features
All are proposed, not implemented. Use the existing v2 authorization, version, error, pagination and disclosure envelope.

| ID | Endpoint and contract | Enforcement / storage |
|---|---|---|
| MP1 | GET `/map/layers?context_id=` → layer id, family, render style, attribution, display zoom, status, optional render id | approved source/style registry; no arbitrary URL; external basemap use only under provider terms; EO uses OB3 |
| IN1 | GET `/investigations/{id}/insights?question_id=&evidence_version_id=` or scoped guest preview POST `/insights/preview` → typed cards with statement template, source/version refs, metric refs, scope, limitation and availability | evidence and limitation services compile only permitted facts, reviewed claims and manifest outputs; cached by scope+versions+disclosure epoch; no automatic conclusions; optional AI1 separate |
| PX1 | POST `/evidence-versions/{id}/pixel-inspection` `{coordinate:{lon,lat},band_keys:[...],grid_version}` → cell row/col, grid CRS, per-band values/units/QA, representation and method refs | authorized, bounded single point and approved bands, only staged verified raster; quota, no remote URL, no guest compute; nodata null |
| EC2 | GET `/investigations/{id}/ecology?view=&state=&taxon=&from=&to=&cursor=` → eligible survey/occurrence refs, effort, state, temporal support, permitted habitat/relationship summaries | same public projection/ACL before filter and counts; non-detection requires target and survey effort; temporal aggregation explicitly qualified |
| BK1 | POST `/me/bookmarks` `{node_id,kind}`; DELETE `/me/bookmarks/{id}`; GET `/me/bookmarks` → actor-owned saved references | authenticated and current target visibility; stale or withdrawn target suppressed; no public popularity signals |

These operations are additive to the main catalogue, not a replacement for the observed API families. Actual schemas and OpenAPI tests must be reconciled against current repository before coding.

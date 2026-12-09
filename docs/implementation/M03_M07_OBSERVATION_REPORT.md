# M03–M07 observation report (batch D-B-0)

In progress. Each module section is written when its slices are committed. Statuses use the Definition of Done in `BSO_Module_Definition_of_Done.md`. "Verified" means a test or a real-stack run was executed and exited 0; the PROJECT_STATE ledger holds the commands and exit codes.

## Foundation closure (before M03)

| Item | Result |
|---|---|
| Backup/restore with withdrawal ledger | Verified locally: drill run 4, 0 failed checks (D-F-13). Restore to a closed gate in 17.1 s; to serving in 32.2 s |
| Worker overwrite protection | Verified on real MinIO: `If-None-Match` → 412, bucket versioning (probe-only run) |
| NDVI slowness | External transfer bottleneck (483 MB whole-band downloads for a 220 KB output), not a worker defect. Resolved in M04-S3 (D-M04-3): AOI window reads through the SSRF-pinned client; the real NDVI job took 25 s (was 225–1417 s) |
| Clean-clone `make ci-local` | 0 failed at `6fbfa2d` |
| Remote CI, Auth0 tenant, Docker cache cleanup, secret rotation | Owner actions; not performed |

## M03 — Place exploration & handoff

Commits: `7f10554` (S1a), `620241d` (S1b), `39875d2` (S2), `bcfec2d` (S3). Decisions D-M03-1..4.

| DoD criterion | Status | Evidence |
|---|---|---|
| Map and non-drag AOI controls produce the same validated canonical geometry | **Verified** | `admission.aoi_facts`: one canonical form for every entry point. `test_m03_aoi.py`: a clockwise drag with a repeated vertex equals typed corners. Live: a clockwise city box is returned counter-clockwise |
| City-scale discovery is distinct from small-area analysis | **Verified** | Discovery ≤25 000 km²; NDVI ≤25 km² per method (`analysis_max_km2`); pixel budget separate. T01 test: a 741 km² city is discoverable, the job is refused before any insert, and a refined area is accepted. UI refine control: 226.3 km² → 22.4 km² (real stack) |
| Map/list/keyboard flows | **Verified (partial T24)** | Keyboard-only place → area flow; accessible names on /map, /handoff and the studio (e2e). Not automated: contrast, screen-reader equivalents, mobile |
| Request cancellation and stale-response suppression | **Verified** | Explore and studio discovery keyed by area with an abort signal. e2e: the superseded request is aborted and its late answer never shown; the mutation without the signal fails the test |
| Login handoff: explicit, one-time, short-lived | **Verified** | `bso.handoff_draft` (0026), 15 min, HttpOnly cookie only, explicit Restore/Discard, one-time claim. 11 API tests + real-stack journey with a reload between save and restore |
| Cancellation, expiry, wrong account, shared-device clearing, competing revisions | **Verified** | OIDC cancel keeps the draft and returns to the choice; expiry; another person's sign-in discards it (mutation check); wrong account never restores; sign-out clears it; revision compare-and-set on update and on claim |
| No geometry in URLs (T31) | **Verified** | Place selection in memory; e2e asserts URLs; real journey: no request URL carried geometry or a geocoder |
| Place search provider | **Implemented** | Backend broker (A04): explicit submit, 1 req/s app-wide, cache, whitelist, attribution, no identity upstream. The browser calls no geocoder |

**Not done / owner or participant items:**
- Release condition (agree search provider terms, language and non-visual alternatives with participants): participant work, not engineering.
- Cache and pacing are per API process (`shortcut:` in D-M03-1); multi-process needs a shared limiter.
- An automated accessibility scanner (axe-core) would be a new dependency; not added.

**M03 verdict:** engineering criteria verified locally; T24 partial; release condition open (participants).

## M04 — Sources, evidence and source imagery

Commits: `42a5b56` (S1), `f01741e` (S2), `a37573b` + `bc10837` (S3), `b0a5b29` (S4a), `996541d` (S4b). Decisions D-M04-1..6. Study: [RASTER_ACCESS_STUDY.md](RASTER_ACCESS_STUDY.md).

| DoD criterion | Status | Evidence |
|---|---|---|
| Earth Search evaluated by live smoke and fixtures | **Verified** | Live trace of both catalogues saved as fixtures (`live_20261209_*`). Explore, studio and the evidence panel default to Earth Search (no credentials); the Copernicus adapter is kept |
| Licence, product/baseline, exact source snapshot, asset representation recorded | **Verified** | Passport: licence snapshotted per version from the live collection (0028); baseline; snapshot id and sha256; per-asset scale, offset, nodata and type (absent = UNKNOWN). The passport UI had never matched the API and was fixed. Real journey screenshot `evidence/m04-s4-passport.png` |
| Provider error, truncated, no matches, unsupported source stay distinct (T02) | **Verified** | Outcome `complete` / `truncated` / `no_matches`; errors `provider_not_configured` / `provider_disabled` / `collection_not_supported` / `provider_timeout` / `provider_error`; each shown in its own words (e2e for 504, 502, 422); no fallback provider |
| Bounded search, pagination, completeness | **Verified** | Pages followed to the cap; provider `next` links must stay on the endpoint host. Live: CDSE 130/241 in 4 requests, Earth Search 130/243 in 3, all on the configured host |
| Cloud filter honesty | **Defect found and fixed** | Earth Search ignored the CQL2 filter silently (a "≤30 %" search returned 99 % scenes). It now uses the `query` extension, or filters locally with an unknown total; `cloud_filter` is reported |
| Duplicate acquisitions do not erase product differences (T03) | **Verified** | One `acquisition_key` rule for discovery and registration (0027). Both catalogues give the same key for the same acquisition; reprocessed baselines are grouped, not merged; unknown identity is counted apart. Recorded deviation from ARCHITECTURE §77 (D-M04-4) |
| Raster access efficiency study | **Verified, adopted** | Guarded range reads through rasterio `opener=` over the SSRF-pinned client. Pixel hashes equal the `/vsicurl/` and whole-file paths. Real NDVI 25 s (was 225–1417 s); 3.5 MB read instead of 483 MB |
| Approved staged assets via authorized internal TiTiler | **Verified** | `source_preview 1.0.0`: provider TCI clipped by the worker, fenced, manifest + ETag, read-only tiler key; owner 200, guest 404 (storage-check). Real UI journey: `evidence/m04-s4-source-preview-map.png` |
| Arbitrary URLs blocked, no remote tiler egress (T22) | **Verified** | Only products-bucket objects rendered, with render parameters fixed per operation. Live: the tiler cannot resolve the internet, reach the metadata IP or fetch via GDAL `/vsicurl/` |
| Burst panning and resource limits (T22) | **Verified** | 200 concurrent tiles: 200/204/503 only (Retry-After 1), tiler peak 248–450 MB under its 2 GiB cgroup limit, still answering afterwards |
| No synthetic imagery presented as observation | **Verified** | No bundled images; honest fallbacks; Esri basemap labelled "Mixed dates, not evidence" (e2e) |

**Ledger correction (D-M04-2):** the M03-S3 and M04-S1 e2e rows claimed exit 0 while one test had failed (`tail -1` hid it). Rows corrected; gates now read pass and fail lines and exit codes.

**Recorded for M05 (D-M04-6):**
- The NDVI form submits two inputs to a one-scene operation, so it always fails with INPUT_COUNT_UNSUPPORTED.
- Shed tiles are not retried by the map.
- Evidence version numbers count across investigations.

**Not done:**
- No automated live-provider smoke in CI (network, by design).
- The ETag is not a content digest; recorded as a limitation in every manifest input.

**Evidence to retain (DoD):**
- Real catalogue trace: fixtures `live_20261209_*`.
- Passport: contract fixture `apps/api/tests/fixtures/passport_contract.json`, asserted equal to `build_passport` and rendered by `passport.spec.ts`; screenshot.
- Asset checksum: `storage-check` hashes the stored NDVI and preview objects against their manifests (220 386 and 167 104 bytes, match). Source inputs are pinned by ETag, which is not a content digest.
- Tile/egress tests: `test_m02_tiles.py` and `storage-check` (T22).

**Release condition ("only for source representations whose access and calibration are understood"):**
- Access is understood for Earth Search `sentinel-2-c1-l2a` https COGs.
- CDSE s3:// assets are refused and not released.
- Calibration for analysis (scale and offset against the baseline rule) is M05 work, so the analytical release condition is **not yet met**.
- Previews involve no calibration.
- No release or deployment is authorized in this batch.

**Checks after the review (D-M04-7):**
- Previews cannot become evidence: the first version of this claim was false (publication made every output evidence). Fixed in D-M04-8; visual-only operations now publish no evidence.
- Version listings do not leak across accounts (checked live: B saw only its own version; a guest got 404). Version numbers still reveal how many other registrations of a public item exist.
- The preview button follows the job to its final state.

**M04 verdict:** "what must work" and "evidence to retain" are verified locally on the real stack and live catalogues. The release condition is met for access, and calibration is pending in M05.

## M05 — Scientific comparison and processing

Commits: `4ccbb76` (S1), `99d5d50` (S2), `fbf8076` (S3), S4 (this section). Decisions D-M05-1..4.

| DoD criterion | Status | Evidence |
|---|---|---|
| Asset-specific scale/offset (incl. pre-adjusted), nodata, native grid, mask policy, common valid area against golden arrays | **Verified** | `sentinel2_ndvi 2.0.0`: calibration from each asset's declared `raster:bands`, applied once. The baseline only cross-checks (raw vs pre-adjusted); missing or conflicting metadata blocks (T04). Golden arrays: raw = pre-adjusted = 0.6, where a double offset would give 1.0; per-reason masks; NaN never 0. AOI polygon by pixel centre; SCL nearest onto the 10 m grid |
| Server evaluates measurement compatibility; visual comparison separate; numeric subtraction blocked | **Verified** | One rule (`processing/compatibility.py`): same quantity, method profile, CRS, grid and AOI, or refused with every reason. Radar vs optical refused (T05); cross-zone unavailable, no reprojection (T33). Live: two NDVI products allowed; raw scene vs product refused. Visual comparison always allowed, each layer with its own legend |
| Persist exact evidence/AOI/method versions, grid, masks, environment, output hash, stats; replay or mark missing inputs | **Verified** | Manifest: inputs with band, asset key, calibration and ETag; AOI version; method profile; grid; statistics; software; output sha256. Replay (T34): source reads pinned by ETag, products by sha256. Live, both reproduced with max abs diff 0.0 (60 082 and 59 591 px). A gone input version is ORIGINAL_INPUT_UNAVAILABLE |
| Area-weighted statistics; scene cloud never used as AOI percent (T33) | **Partial** (D-M05-5: equal pixel areas by pixel-centre rule, so equivalent to a pixel count; fractional edge weights pending) | Usable coverage = valid area / AOI polygon area. Live Bellandur 23 Nov 2026: AOI 6.010 km², valid 5.959 km², 99.2 %, mean 0.564 |
| Bounded real comparison | **Verified** | `ndvi_difference 1.0.0`, 29 Oct → 23 Nov 2026 on 43PGQ: common 5.959 km², missing only in the later scene 4.91 ha, mean difference −0.0132. Products staged by the worker parent by sha256; the child has no credentials |
| Lease fencing and stale staging cleanup (T07) | **Verified** | Fencing: existing worker test. Cleanup: `sweep_stale_products.py`, a dry run unless `--delete`; live, a planted orphan was listed and removed, and the published object was intact |
| First real Sentinel-2 processing journey in the UI | **Verified** | The form had been mounted nowhere; it is now in the Map tab, and details show method, statistics and not-validated status. `evidence/m05-ndvi-journey.png` |

**Defects found and fixed:**
- Publication made every output DERIVED_PRODUCT evidence, previews included (D-M04-8).
- An S3-dropped keep-alive connection was reported as "not a GeoTIFF".
- `config_hash` ignored the input order of an ordered operation.
- Bounding-box pixels were counted as "missing".
- A vacuous replay (zero compared pixels) would have counted as reproduced.
- The processing form was orphaned and its details box was empty.

**Evidence to retain:**
- Golden suite: `worker/tests/test_m05_ndvi_method.py`.
- Method profile: `ndvi_method.METHOD_PROFILES`.
- Bounded comparison and replay report: `make storage-check` (PROJECT_STATE rows).

**Release condition: not met (reviewer action).** A scientific reviewer must validate the method profile `s2-l2a-ndvi-scl-strict/1`. Open questions for them:
- excluding negative reflectance removes water;
- the SCL class list;
- EMPIRICAL vs INFERRED for computed products.

Cross-zone and unvalidated harmonisation stay unavailable.

**Not done:**
- Only Earth Search; CDSE s3 assets are refused, not normalised.
- No radar operation exists, so T05's radar refusal is proven by the rule test only.
- The evidence list does not yet say "not validated".
- There is no UI to start a difference or a replay; both are API only, pending M06 Comparison Studio.

| Comparison Studio / Many Eyes Lens experience (approval §7) | **Verified** (D-M05-6, D-M05-7: method, provenance and limitations per layer; Compare-tab Split shows real layers; masked pixel null against the real tiler) | Map tab: compare two NDVI results with the server's verdict and reasons; difference only when allowed; replay button; side by side, synchronized maps with per-layer side, opacity and legend; pixel inspection (no valid value ≠ 0); shed tiles retried. Live: `evidence/m05-compare-journey.png` |

**M05 verdict (D-M05-5, D-M05-6):** engineering DoD verified locally on the real stack, including the approval's comparison experience. Two items stay open: T33 area weighting at the area's edge is partial and moves to M06's fractional weights; the release condition awaits a scientific reviewer.

## M06 — Blind Spot Explorer (in progress)

| DoD criterion | Status | Evidence |
|---|---|---|
| Six exclusive missingness classes, versioned QA policy, nearest 20 m SCL, footprint and weighted AOI intersections; area partition closes within tolerance (T06, T33) | **Verified** (D-M06-1) | Golden fixture: hand-counted areas within 3 m², 2×2 SCL blocks, AOI past the raster edge. Live 23 Nov 2026: closure 1.6e-7 over 6.010 km². A partition that does not close fails the job |
| Persist each assessment with method, denominator, scope, exact evidence and mask asset; map and text alternative; contributed limitations separate | **Verified** (D-M06-1) | The manifest `method` is the assessment record; the class raster is stored by checksum; no evidence created; replay reproduced. Missing Map: map plus an equivalent table; contributed limitations under their own heading. `evidence/m06-missing-map.png` |
| Distinguish incomplete search, no usable observation and unknown quality; detectability is not a probability | **Partial** | Unknown quality is its own class; detectability and capability texts carry no probabilities. Temporal availability (incomplete search, provider failure, missing opportunity) is next |

**M06 update (2026-12-09, slice E, D-M06-3, D-M06-2):** temporal availability (D-M06-2) is verified: search outcome, gaps longer than the nominal revisit labelled "not confirmed", usability per scene, question periods; the server runs the search, nothing is persisted. The Blind Spot Explorer (Screen 04) structure is built: Coverage, Uncertainty (human-recorded limitations and annotations, apart from computed) and Observation gaps views, with why / might-be-missing / observe-better panels. Still open: expert thresholds for the policies (owner), no computed-uncertainty or gap map layers, detectability and capability are text only. No combined confidence figure by design (invariant 7).

## M07 — Questions and Many Ways of Knowing (slice F, D-M07-1)

| DoD criterion | Status | Evidence |
|---|---|---|
| Versioned capability registry and question requirements; each match has method, conditions and source reference | **Verified locally** | `registry.json` (version + SHA-256 echoed in each response), migration 0029 (requirements on a new question version, wording untouched); `test_m07_capabilities.py` (registry validity, version rows, unknown property rejected) |
| Distinguish a potential method from retrieved data or an active proposal; unknown coverage is not absence | **Verified locally** | Six groups; "Methods below are possibilities, not data that exists for this place"; no match returns an explicit unresolved entry; availability derived from `providers.toml`; `ways-of-knowing.spec.ts` |
| Complete flows in manual mode, retain edits, accessible language | **Partial** | Whole flow works with no AI; each save is a new version. Not done: autosave, rich text, related-question search, visibility choice (M08/M09); screen-reader and contrast checks not automated |
| Situated and creative knowledge not forced into measurement categories | **Verified locally** | Registry validator rejects measurement-style limits or inference on those entries; UI shows none |
| Release condition: agree framing with participants | **Open** | Registry is `NOT_VALIDATED`; expert review and participant teach-back are owner items |

Not run on the dev stack: the API image rebuild is blocked by the network, so migration 0029 is applied only to the disposable test DB.

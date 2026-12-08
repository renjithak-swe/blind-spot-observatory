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

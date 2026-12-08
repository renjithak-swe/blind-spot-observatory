# M03-S1 plan: canonical AOI, place-search broker, no geometry in URLs

Batch approval D-B-0. DoD M03, tests T01, T24, T30, T31 (URL part). ADR A04 (broker), A08.

## Findings (inspection 2026-12-08)
- The browser calls `nominatim.openstreetmap.org` directly in four places:
  - `shared/map/AoiPicker.tsx:129`
  - `features/explore/pages/MapExplorePage.tsx:257`
  - `features/welcome/pages/WelcomePage.tsx:27`
  - `features/contributions/components/ContributionForm.tsx:83`

  This leaks the user's IP and search text to a third party, cannot honour Nominatim's one-request-per-second limit across users, and contradicts A04 (backend broker, explicit submit, no autocomplete).
- Geometry in URLs (T31): `/map?w=&s=&e=&n=&label=`. Welcome builds it and Explore reads it; Explore → Comparison Studio does the same (`MapExplorePage.tsx:498, 634`, `ComparisonStudioPage.tsx:311`).
- Server `admission.validate_aoi` checks structure, vertices, validity and geodesic area (≤ `max_aoi_km2` 25 000 km², a discovery-scale cap). It returns the input unchanged: there is no canonical form.
- No analysis-scale limit exists. T01 expects ≤ 25 km² for analysis; only the infrastructure pixel budget (5e7) applies. The Comparison Studio form submits no AOI, so an analysis limit would refuse every UI experiment until the form sends one.

## Slice contents
1. **Canonical geometry, one implementation (server).**
   - `validate_aoi` returns the canonical form: closed rings, RFC 7946 orientation, consecutive duplicate positions removed.
   - It is used by the investigation AOI POST, discovery search and the new route below, and the canonical form is what gets stored.
2. **`POST /api/v1/aoi/validate`** (public, `peer_rate_limit`).
   - Geometry goes in the body, never the URL.
   - Returns the canonical geometry, geodesic area, bbox and eligibility: `discovery` (≤ max_aoi_km2) and `analysis` per operation (≤ the method limit).
   - The client shows the server's answer and duplicates no area rule.
3. **`POST /api/v1/places/search`** (public, `peer_rate_limit`): the Nominatim broker.
   - Explicit submit only.
   - Global limit of 1 request/s with a short queue, in-process TTL cache, query length cap.
   - Generic User-Agent with no personal data.
   - Fixed upstream host on the SSRF allowlist; injectable transport for tests.
   - Returns name, bbox, centroid and OSM type/id only, plus the attribution "© OpenStreetMap contributors".
   - A place bbox is discovery-eligible, never analysis-eligible by default.
4. **Method-level analysis limit.** `settings.analysis_max_km2` per operation (default 25 km² for `sentinel2_ndvi`), separate from `max_aoi_km2` and the pixel budget. Enforced at experiment creation together with the Comparison Studio form fix (send the investigation's AOI version). Update the tests that create AOI-less experiments. If the form fix is not in the same commit, enforcement waits.
5. **Web.**
   - All four call sites use the broker, on explicit submit.
   - Bbox/coordinate entry (non-drag) validated by the server.
   - Geometry passed between pages in memory: a module store, lost on reload; persistence is the explicit S2 handoff.
   - Discovery and validate requests are cancelled with `AbortController`, and stale responses are dropped by request id when the AOI changes.
   - OSM attribution shown.
6. **Tests.**
   - API: canonicalisation, validate route, broker (MockTransport, rate limit, cache, field whitelist), analysis limit, access inventory.
   - e2e: keyboard bbox entry → validate → discovery; stale response suppressed; no geometry in any URL across the journey.

## M03-S2 (next): guest → authenticated handoff
Against the existing identity seam (dev session); no Auth0 needed.
- One-time, short-lived (15 min) server-side draft referenced by an HttpOnly cookie, never the URL.
- Cancel and expiry; shared-device clear at sign-out.
- Wrong account: no restore.
- Multi-tab compare-and-set on the draft revision.

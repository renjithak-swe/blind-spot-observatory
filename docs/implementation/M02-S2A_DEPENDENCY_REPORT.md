# M02-S2A dependency security report

Checked 2026-12-08 against current advisories (`npm audit` with the GitHub advisory database; OSV `querybatch` for Python). None of this relies on earlier notes.

## npm (`apps/web`), before → after
| Advisory | Package (before) | Severity | Reachable in BSO? | Exposure | Patched | Action |
|---|---|---|---|---|---|---|
| GHSA-jrc7-96c5-q579: XSS sanitizer bypass in `DOM.sanitize()` (live NamedNodeMap removal skip) | maplibre-gl 4.7.1 | critical | 4.7.1 sets attribution HTML with **no** sanitizer at all, so exposure rests entirely on attributions staying constant. Every attribution in BSO is a hard-coded constant, so it is not exploitable through the inspected paths today. **Still remediated**, because any data-driven attribution or future style source would make it reachable | runtime (browser bundle) | ≥ 5.24.1 | **upgraded to 5.24.1**, the smallest patched release. A 4→5 major is required |
| GHSA-4w7w-66w2-5vf9 path traversal in optimized-deps `.map`; GHSA-rq7h-c2jc-7f22 / GHSA-fx2h-pf6j-xcff `server.fs` bypasses; GHSA-9jrq-w75r-8gcw cross-origin script via custom middleware | vite 5.4.21 | moderate / low | dev server only (`vite dev`, `vite preview`); not in the production bundle | development / CI hosts | 6.4.4+ (≤6.4.3 affected) | **upgraded to 6.4.6** (latest 6.4 patch) |
| GHSA-587h-7wmj-h5pm (high), GHSA-r825-w8mm-5pxw, GHSA-v6wh-96g9-6wx3, GHSA-698v-4r3x-3vcv: `launch-editor` bundled in vite (mostly Windows) | vite 5.4.21 | high / moderate | dev server "open in editor" only | development hosts | vite 6.4.4+ | fixed by the vite upgrade |
| GHSA-67mh-4wv8-2f99: any website can send requests to the esbuild dev server | esbuild 0.21.5 (via vite) | moderate | dev server only | development hosts | > 0.24.2 | now **0.25.12** through vite 6.4.6 |

Result: `npm audit` → **0 vulnerabilities** (was 1 critical, 1 high, 1 moderate). `@playwright/test` 1.65.2 (S1A) adds none.

**Compatibility.** `@vitejs/plugin-react` 4.7.0 peer range includes vite 6. TypeScript compiles against MapLibre 5 types without changes. `npm ci` resolves all 100% of packages from `registry.npmjs.org`. The lockfile diff contains only MapLibre 5's own packages (`@maplibre/*`, geojson-vt and vt-pbf moved under `@maplibre`, old `@types/*` dropped), vite 6's (`fdir`, `tinyglobby`, `picomatch`) and esbuild platform binaries.

**MapLibre 5 verification** (`tests/e2e/maplibre.spec.ts` + `security.spec.ts`, real browser, synthetic fixtures):
- **Explore map:** init, Esri basemap tile requests, attribution, click-to-select AOI (the outline is measured in canvas pixels, with DOM overlays hidden), wheel zoom (scale bar changes), drag (the same pixel picks other coordinates), and a basemap switch that keeps the selection.
- **Comparison studio:** map, AOI layer, attribution, empty-result state.
- **Investigation map:** AOI boundary, NDVI raster layer from a manifest. A TiTiler tile URL is requested. Every non-app host is recorded and blocked in tests, including other local ports such as a dev TiTiler on `:8080` (that one leaked before the review fix). Zoom controls work.
- **Annotations:** layer, popup (C5), remount and StrictMode.
- **Not covered:** the `AoiPicker` place-search flow, because it calls a geocoder (M03 scope).

**Defect found by review and fixed:** a basemap switch lost the AOI selection outline (pre-existing, also in 4.x). In the `style.load` handler, `isStyleLoaded()` was still false while the new tiles loaded, so the overlay was skipped. The same guard could also skip drawing on a click made during tile loading. Fix: the source and layers are added on every `style.load`, and a selection only calls `setData`. The old code fails the test. `setStyle(..., { diff: false })` guarantees the event fires; it is not proven necessary, because MapLibre 5 already reloads fully for these styles.

**Defect found and fixed** while verifying tile integration: enabling an NDVI layer crashed the page with React error #185. `LayerRow` published a new layer object to its parent during render, which looped. This was pre-existing and independent of MapLibre. Fixed by publishing from an effect.

## Python (`uv.lock`)
`uv export --frozen --all-packages --all-extras` gives 100 pinned packages. OSV `querybatch` returned **0 advisories**. A control query for jinja2 2.10 returned 12, so the query method works.

## Containers
| Image | Issue | Slice |
|---|---|---|
| `apps/web/Dockerfile` build stage `node:20-alpine` | Node 20 is EOL | **changed to `node:24.23.0-alpine`** (matches `.nvmrc`) |
| `nginx:alpine`, `python:3.12-slim`, `postgis/postgis:16-3.4-alpine`, `pgsty/minio:RELEASE…` | tags not digest-pinned | M02-S2B (pinning, non-root, provenance) |
| `ghcr.io/developmentseed/titiler:latest` | floating tag, unrestricted URL fetching | M02-S2B / M02-S4 |

No image vulnerability scan was run: no scanner (e.g. Trivy) is installed, and installing one is out of scope for this slice. **Not verified.** Recommended: an image scan in CI once images are digest-pinned (S2B).

## Not done
- No `npm audit fix --force` and no blanket upgrades.
- React 18, react-router 7 and TanStack Query were not changed: they have no advisories.

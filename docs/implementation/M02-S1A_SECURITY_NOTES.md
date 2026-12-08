# M02-S1A security notes: rendering sinks and thumbnail origins

Written 2026-12-08. Code: `apps/web/src/shared/map/InvestigationMap.tsx`, `apps/web/src/features/discovery/thumbnailPolicy.ts`. Guards: `apps/web/scripts/check-html-sinks.mjs`, `apps/web/tests/e2e/security.spec.ts`, `apps/web/tests/unit/thumbnailPolicy.test.ts`.

## C5 fix
The annotation popup is built from DOM nodes. Every field is set with `textContent` and passed to `Popup.setDOMContent`. No HTML string and no sanitiser are involved, because nothing needs rich HTML. Line breaks in descriptions are kept with `white-space: pre-wrap`. An empty description shows "No description provided".
While testing, a second defect showed up: the click handlers were registered again on every annotation update, which stacked duplicate popups. They are now registered once per map.

## Thumbnail origin policy
| Provider | Approved hosts | Basis (measured 2026-12-08) |
|---|---|---|
| `earth_search` | `e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com` (exact) | STAC fixture thumbnail/preview hrefs. `curl -I` → 200 `image/jpeg` with no redirect. Also in `providers.toml` `asset_hosts` |
| `copernicus` | none (thumbnails disabled) | The fixture thumbnail `catalogue.dataspace.copernicus.eu/odata/v1/Assets(…)/$value` returns 301 → `download.dataspace.copernicus.eu`, served as `application/octet-stream`. The browser follows redirects that client code cannot see or constrain |
| anything else | none | unknown provider → "Thumbnail unavailable" |

Rules: `https:` only. No username or password. Default port only. Exact hostname match (the `URL` parser lower-cases hosts; no suffix or substring rules). The hosts table is keyed by provider id with an own-property check. The normalised `URL.href` is what gets rendered. Images use `referrerPolicy="no-referrer"`. Adding a host needs a fixture or live observation, a redirect check and a DECISION_LOG row.

## Residual risks (not solved by this slice)
- **Not a privacy boundary.** An approved thumbnail is still fetched directly by the viewer's browser. AWS/Element 84 sees the viewer's IP, user agent, time and the scene being viewed. Only the referrer is suppressed. Removing this needs server-side staging or proxying of approved assets (M02-S4 / M04).
- **Redirects.** S3 REST object URLs do not redirect today. If the bucket or provider starts redirecting, the browser follows without any check. A CSP `img-src` allowlist would constrain redirect targets. It belongs with HTTP security headers (M02-S2B/infra), not here.
- **Client-side only.** The API still returns raw provider hrefs. Any other client, or a future screen that skips `itemThumbnailUrl`, is not covered. The policy lives in one helper, and browser tests cover both screens that render thumbnails (discovery panel, comparison studio).
- **Basemaps.** Map views load constant basemap tiles from `tile.openstreetmap.org`, and the comparison studio also loads Esri imagery from `server.arcgisonline.com`, with the same IP exposure. Out of scope (M03/M04).
- **Comparison studio has no thumbnails in practice.** It searches only `copernicus`, whose thumbnails are disabled, so every studio card shows "Thumbnail unavailable" until CDSE thumbnails can be staged server-side.
- **Failed loads.** An approved image that fails (404, network) switches to the unavailable state. A redirect that the browser follows successfully is not detectable.
- **Sink guard limits.** It does not see dynamic property keys (`el[k] = v`), aliased methods, or sinks inside dependencies (e.g. MapLibre attribution, D-M00-14, fixed by the S2A upgrade).

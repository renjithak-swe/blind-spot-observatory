# M02-S1A plan: critical application security remediation (approved D-S1A-1; implemented 2026-12-08)

> Owner decisions overrode this plan: exact-host thumbnail allowlist (not any https), Playwright only, AST sink guard. See D-S1A-1..3 and [M02-S1A_SECURITY_NOTES.md](M02-S1A_SECURITY_NOTES.md).

**Objective.** Remove the stored XSS C5 and show, with a repeatable check, that no other rendering surface turns stored or provider data into HTML or into a script/navigation URL. Scope: D-S1-2. Order: directly after S1 (D-S1-3).

## Survey (2026-12-08, `apps/web/src`, read-only grep)
| Surface | Sink | Data source | Finding |
|---|---|---|---|
| Annotation map popup | `InvestigationMap.tsx:145` `Popup.setHTML` with template string | contributor `annotation_type`, `epistemic_class`, `description` (stored) | **C5, critical: stored XSS** |
| Contributions, annotations, proposals, reviews, limitations, claims lists | JSX text nodes | stored text | React escapes them. No other `innerHTML`, `dangerouslySetInnerHTML`, `insertAdjacentHTML`, `eval` or `new Function` found |
| Provider thumbnails | `<img src={href}>` (`DiscoveryPanel.tsx:71`, `ComparisonStudioPage.tsx:174,450`) | STAC asset `href` from provider responses | No script execution via `img src`. Risks: a non-https or arbitrary-host URL causes a third-party request that leaks the viewer's IP (privacy). **High-or-lower, not C5-class** |
| Links built from data | none (`href={…}`, `window.open`, `location.*` absent) | — | none |
| Markdown / rich text / stories / AI output | not implemented (M13, M15 missing) | — | No surface yet. Rule for later: render as text; add a sanitiser only where rich HTML is truly needed |

## Proposed changes (smallest complete set)
1. **C5:** build the popup with DOM nodes and `textContent`, passed to `Popup.setDOMContent`. No HTML string and no sanitiser, because no rich HTML is needed.
2. **Thumbnail URLs:** one shared helper accepts only `https:` URLs (the URL constructor; returns null otherwise), used at the 3 `<img>` sites. A host allowlist from the provider config is **optional**; owner decision below.
3. **Regression guard:** `scripts/check_html_sinks.py`, added to `make check-assets`'s CI job. It fails if `setHTML`, `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `dangerouslySetInnerHTML`, `document.write`, `eval(` or `new Function` appears in `apps/web/src` outside an explicit, commented allowlist (empty now).
4. **Test:** no web test runner exists. Proof is the sink check, plus a browser check (playwright-cli): an annotation whose description is `<img src=x onerror=alert(1)>` renders as literal text in the popup, with no dialog and no console error.

## Files
`apps/web/src/shared/map/InvestigationMap.tsx`, a small URL helper in `apps/web/src/shared/`, the 3 thumbnail sites, `scripts/check_html_sinks.py`, `Makefile`/`ci.yml` (one step), docs. No API/schema/dependency changes.

## Out of scope
MapLibre ≥5.24.1 upgrade (S2A, D-M00-14). Server-side input validation for annotation text (stored data stays as entered; escaping happens at render). CSP headers (S2B/infra).

## Open decisions for the owner
1. Thumbnails: `https:` only (default), or also restrict to provider hosts from `providers.toml`?
2. Is the playwright-cli browser check enough as evidence, or should S1A also add a web unit-test runner (vitest; new dev dependency)?

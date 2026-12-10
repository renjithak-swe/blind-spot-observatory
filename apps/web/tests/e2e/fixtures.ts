// Shared fixtures for the browser tests: synthetic data only, all non-local requests recorded and
// blocked (the approved thumbnail host is answered locally), /api answered from per-test maps.
import { expect, type Page } from "@playwright/test";

// Ports of the app servers in playwright.config.ts (preview, dev).
const APP_PORTS = new Set(["4173", "5174"]);
export const INV_ID = "00000000-0000-4000-8000-000000000001";
export const APPROVED_HOST = "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com";
// Constant basemap tile hosts in the app (not data-driven); requests to them are blocked here.
export const BASEMAP_HOSTS = new Set(["tile.openstreetmap.org", "server.arcgisonline.com"]);
export const nonBasemapHosts = (urls: string[]) => [...new Set(urls.map((u) => new URL(u).hostname))].filter((h) => !BASEMAP_HOSTS.has(h));
export const PNG_1PX = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
  "base64",
);

// Square around the map's default centre (InvestigationMap: [77.6478, 12.9153], zoom 12),
// large enough to sit under the centre of the map canvas.
export const SQUARE = JSON.stringify({
  type: "Polygon",
  coordinates: [[[77.60, 12.87], [77.70, 12.87], [77.70, 12.96], [77.60, 12.96], [77.60, 12.87]]],
});

export interface Recorded { external: string[]; unmocked: string[]; dialogs: string[] }

export function annotation(description: string, epistemic_class = "SITUATED") {
  return {
    id: "00000000-0000-4000-8000-0000000000a1",
    annotation_type: "SPATIAL",
    epistemic_class,
    description,
    has_geometry: true,
    geometry_geojson: SQUARE,
    temporal_start: null,
    temporal_end: null,
    evidence_version_id: null,
    created_at: "2026-12-01T00:00:00Z",
  };
}

export const investigation = {
  id: INV_ID,
  slug: "synthetic-test",
  title: "Synthetic test investigation",
  status: "ACTIVE",
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
  primary_question: "Synthetic question?",
  questions: [],
  aoi: null,
};

export async function mockApp(page: Page, api: Record<string, unknown>): Promise<Recorded> {
  const rec: Recorded = { external: [], unmocked: [], dialogs: [] };
  page.on("dialog", (d) => {
    rec.dialogs.push(`${d.type()}: ${d.message()}`);
    void d.dismiss();
  });
  // Guest session by default (M01-S4 cookie session); a test may pass its own answer.
  api = { "GET /api/v1/auth/session": { authenticated: false, methods: { oidc: false, dev: true } },
    "POST /api/v1/terrain/summary": { status: "ok", min_m: 860, max_m: 916, mean_m: 879, relief_m: 56, sample_spacing_m: 31,
      limits: ["A surface model: the heights include buildings and tree canopy, not only bare ground."], attribution: "fixture", source: "Copernicus DEM GLO-30" },
    ...api };
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    // Only the app's own origin is local; other local ports (e.g. a dev TiTiler on :8080) are
    // treated as external: recorded and blocked.
    if ((url.hostname === "127.0.0.1" || url.hostname === "localhost") && APP_PORTS.has(url.port)) {
      if (!url.pathname.startsWith("/api/")) return route.fallback();
      const key = `${route.request().method()} ${url.pathname}`;
      // The Landsat search is a second discovery call: empty unless a test supplies "LANDSAT".
      if (key === "POST /api/v1/discovery/search" && key in api && route.request().postDataJSON()?.collection === "landsat_c2_l2") {
        return route.fulfill({ json: api.LANDSAT ?? { ...(api[key] as object), collection: "landsat_c2_l2", items: [], total_returned: 0, total_matched: 0, distinct_acquisitions: 0, unknown_identity: 0, truncated: false, outcome: "empty" } });
      }
      if (key === "POST /api/v1/discovery/search" && key in api && route.request().postDataJSON()?.collection === "sentinel_1_grd") {
        return route.fulfill({ json: api.RADAR ?? { ...(api[key] as object), collection: "sentinel_1_grd", items: [], total_returned: 0, total_matched: 0, distinct_acquisitions: 0, unknown_identity: 0, truncated: false, outcome: "empty" } });
      }
      if (key === "POST /api/v1/scene-views") return route.fulfill({ contentType: "image/png", body: PNG_1PX });
      if (key in api) return route.fulfill({ json: api[key] });
      rec.unmocked.push(key);
      return route.fulfill({ status: 404, json: { detail: "not mocked" } });
    }
    rec.external.push(url.href);
    if (url.hostname === APPROVED_HOST) {
      return route.fulfill({ contentType: "image/png", body: PNG_1PX });
    }
    return route.abort("blockedbyclient");
  });
  return rec;
}


/** Number of near-ivory pixels the element itself renders (decoded in the page; no image library). */
export async function ivoryPixelCount(page: Page, selector: string): Promise<number> {
  // Hide every DOM overlay (cards, controls) so only what the map itself drew is counted.
  const png = (await page.locator(selector).first().screenshot({
    style: `html, body { background: #000 !important; } body * { visibility: hidden !important; background: transparent !important; } ${selector} { visibility: visible !important; }`,
  })).toString("base64");
  return page.evaluate(async (b64) => {
    const img = new Image();
    img.src = `data:image/png;base64,${b64}`;
    await img.decode();
    const c = document.createElement("canvas");
    c.width = img.width; c.height = img.height;
    const ctx = c.getContext("2d");
    if (!ctx) throw new Error("no 2d context");
    ctx.drawImage(img, 0, 0);
    const d = ctx.getImageData(0, 0, c.width, c.height).data;
    let n = 0;
    for (let i = 0; i < d.length; i += 4) if (d[i] > 225 && d[i + 1] > 220 && d[i + 2] > 205) n++;
    return n;
  }, png);
}

/** Opens the Place Observatory (Screen 03) the way a person does: pick a spot on the explore map, then the CTA.
 *  The selection travels in memory only (T31), so the page cannot be opened with a bbox URL. */
export async function openStudio(page: Page): Promise<void> {
  await page.goto("/map");
  const canvas = page.locator(".maplibregl-canvas").first();
  await expect(canvas).toBeVisible();
  await page.waitForTimeout(500);  // the click handler is attached on map load
  await canvas.click({ position: { x: 400, y: 300 } });
  await page.getByRole("button", { name: "Explore this area" }).last().click();
  await expect(page).toHaveURL(/\/explore\/place$/);  // no geometry in the URL
}

export function popupApi(description: string, epistemic_class?: string) {
  return {
    [`GET /api/v1/investigations/${INV_ID}`]: investigation,
    [`GET /api/v1/investigations/${INV_ID}/evidence`]: [],
    [`GET /api/v1/investigations/${INV_ID}/questions`]: { original: [], alternatives: [] },
    [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [],
    // Requested by the overview tab; empty is a valid state for each.
    [`GET /api/v1/investigations/${INV_ID}/limitations`]: [],
    [`GET /api/v1/investigations/${INV_ID}/comparison-assessments`]: [],
    [`GET /api/v1/investigations/${INV_ID}/proposals`]: [],
    [`GET /api/v1/investigations/${INV_ID}/claims`]: [],
    [`GET /api/v1/investigations/${INV_ID}/annotations`]: [annotation(description, epistemic_class)],
  };
}

// Shared fixtures for the browser tests: synthetic data only, all non-local requests recorded and
// blocked (the approved thumbnail host is answered locally), /api answered from per-test maps.
import type { Page } from "@playwright/test";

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
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.hostname === "127.0.0.1" || url.hostname === "localhost") {
      if (!url.pathname.startsWith("/api/")) return route.fallback();
      const key = `${route.request().method()} ${url.pathname}`;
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


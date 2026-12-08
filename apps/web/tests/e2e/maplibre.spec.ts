// MapLibre smoke tests (M02-S2A, maplibre-gl 4 → 5): every map surface initialises, renders its
// sources/layers, shows attribution, navigates and handles its interactions with no runtime errors.
// Synthetic fixtures only; external tile requests are recorded and blocked (see fixtures.ts).
import { expect, test, type Page } from "@playwright/test";
import { INV_ID, investigation, mockApp } from "./fixtures";

/** Collects page errors and console errors, ignoring the blocked-network noise we cause on purpose. */
function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    const t = m.text();
    if (/Failed to load resource|net::ERR_|AJAXError|Failed to fetch|NetworkError/.test(t)) return;
    errors.push(`console: ${t}`);
  });
  return errors;
}

test("explore map: init, attribution, navigation, click-to-select AOI", async ({ page }) => {
  const errors = watchErrors(page);
  const rec = await mockApp(page, {});
  await page.goto("/map");
  const canvas = page.locator(".maplibregl-canvas");
  await expect(canvas).toBeVisible();
  await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText(/Esri|OpenStreetMap|CARTO/);
  expect(rec.external.some((u) => u.includes("server.arcgisonline.com"))).toBe(true); // basemap tiles requested
  const box = await canvas.boundingBox();
  if (!box) throw new Error("no canvas box");
  await canvas.click({ position: { x: box.width / 2, y: box.height / 2 } });
  // Selecting an area shows the honest preview card (H7) and draws the selection layer.
  await expect(page.getByRole("img", { name: "No verified imagery for this area yet" })).toBeVisible();
  await canvas.dragTo(canvas, { sourcePosition: { x: 200, y: 200 }, targetPosition: { x: 260, y: 240 } });
  await page.mouse.wheel(0, -300);
  expect(errors).toEqual([]);
});

test("comparison studio: map with AOI layer and attribution", async ({ page }) => {
  const errors = watchErrors(page);
  await mockApp(page, {
    "POST /api/v1/discovery/search": {
      trace_id: "t", provider: "copernicus", provider_endpoint: "fixture", collection: "sentinel2_l2a",
      items: [], total_returned: 0,
    },
  });
  await page.goto("/explore/compare?w=77.60&s=12.87&e=77.70&n=12.96&label=Synthetic");
  await expect(page.locator(".maplibregl-canvas").first()).toBeVisible();
  await expect(page.locator(".maplibregl-ctrl-attrib").first()).toContainText(/Esri/);
  await expect(page.getByText(/possible observation gap/)).toBeVisible();
  expect(errors).toEqual([]);
});

test("investigation map: AOI boundary, raster tile layer from a processing manifest, navigation", async ({ page }) => {
  const errors = watchErrors(page);
  const aoi = JSON.stringify({
    type: "Polygon",
    coordinates: [[[77.60, 12.87], [77.70, 12.87], [77.70, 12.96], [77.60, 12.96], [77.60, 12.87]]],
  });
  const expId = "00000000-0000-4000-8000-0000000000e1";
  await mockApp(page, {
    [`GET /api/v1/investigations/${INV_ID}`]: { ...investigation, aoi: { id: "a1", version_number: 1, geometry_type: "Polygon", geometry_geojson: aoi } },
    [`GET /api/v1/investigations/${INV_ID}/evidence`]: [],
    [`GET /api/v1/investigations/${INV_ID}/questions`]: { original: [], alternatives: [] },
    [`GET /api/v1/investigations/${INV_ID}/annotations`]: [],
    [`GET /api/v1/investigations/${INV_ID}/limitations`]: [],
    [`GET /api/v1/investigations/${INV_ID}/comparison-assessments`]: [],
    [`GET /api/v1/investigations/${INV_ID}/proposals`]: [],
    [`GET /api/v1/investigations/${INV_ID}/claims`]: [],
    [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [{
      job_id: "j1", status: "SUCCEEDED", created_at: "2026-12-01T00:00:00Z", started_at: null, finished_at: null,
      error_code: null, experiment_id: expId, experiment_name: "Synthetic NDVI", operation_name: "ndvi", operation_version: "1",
    }],
    [`GET /api/v1/processing-experiments/${expId}/manifest`]: {
      schema_version: "1", operation: { name: "ndvi", version: "1" }, inputs: [],
      output: { s3_uri: "s3://bso/synthetic/ndvi.tif", sha256: "0".repeat(64), crs: "EPSG:32643", shape: [10, 10] },
      produced_at: "2026-12-01T00:00:00Z",
    },
  });
  const tileRequests: string[] = [];
  page.on("request", (r) => { if (r.url().includes("/tiles/")) tileRequests.push(r.url()); });
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: "Map", exact: true }).click();
  await expect(page.locator(".maplibregl-canvas")).toBeVisible();
  await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText("OpenStreetMap");
  await expect(page.getByText("AOI boundary shown.", { exact: false })).toBeVisible();
  await page.getByLabel(/Synthetic NDVI/).click();
  await expect.poll(() => tileRequests.length, { timeout: 15_000 }).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Zoom in" }).click();
  await page.getByRole("button", { name: "Zoom out" }).click();
  expect(errors).toEqual([]);
});

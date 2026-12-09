// MapLibre smoke tests (M02-S2A, maplibre-gl 4 → 5): every map surface initialises, renders its
// sources/layers, shows attribution, navigates and handles its interactions with no runtime errors.
// Synthetic fixtures only; external tile requests are recorded and blocked (see fixtures.ts).
import { expect, test, type Page } from "@playwright/test";
import { INV_ID, investigation, ivoryPixelCount, mockApp, openStudio, PNG_1PX } from "./fixtures";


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

test("explore map: init, attribution, navigation, AOI selection survives basemap switch", async ({ page }) => {
  const errors = watchErrors(page);
  const rec = await mockApp(page, {});
  await page.goto("/map");
  const canvas = page.locator(".maplibregl-canvas");
  await expect(canvas).toBeVisible();
  await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText(/Esri|OpenStreetMap|CARTO/);
  expect(rec.external.some((u) => u.includes("server.arcgisonline.com"))).toBe(true); // basemap tiles requested
  const box = await canvas.boundingBox();
  if (!box) throw new Error("no canvas box");
  const centre = { x: box.width / 2, y: box.height / 2 };
  await page.waitForTimeout(500);
  const before = await ivoryPixelCount(page, ".maplibregl-canvas");

  // Click selects an area: honest preview card (H7) and an ivory outline drawn on the map.
  await canvas.click({ position: centre });
  await expect(page.getByRole("img", { name: "No verified imagery for this area yet" })).toBeVisible();
  await page.waitForTimeout(1200); // fitBounds animation (900 ms)
  const selected = await ivoryPixelCount(page, ".maplibregl-canvas");
  expect(selected).toBeGreaterThan(before + 50);

  // Navigation: wheel zoom changes the scale bar; a drag moves the map, so the same pixel picks
  // different coordinates.
  const scale = page.locator(".maplibregl-ctrl-scale");
  const scaleBefore = await scale.textContent();
  await page.mouse.move(box.x + centre.x, box.y + centre.y);
  await page.mouse.wheel(0, 600);
  await expect.poll(() => scale.textContent()).not.toBe(scaleBefore);
  const coords = page.getByText(/° [NS], [0-9.]+° [EW]/).first();
  const label1 = await coords.textContent();
  // A drag outside the selection pans the map.
  await canvas.dragTo(canvas, { sourcePosition: { x: 20, y: 20 }, targetPosition: { x: 220, y: 80 } });
  await canvas.click({ position: centre });
  await expect.poll(() => coords.textContent()).not.toBe(label1);
  // A drag that starts inside the selection moves the box (same size), not the map.
  await page.waitForTimeout(1200);
  const label2 = await coords.textContent();
  const scaleBeforeMove = await scale.textContent();
  await canvas.dragTo(canvas, { sourcePosition: centre, targetPosition: { x: centre.x + 150, y: centre.y + 40 } });
  await expect.poll(() => coords.textContent()).not.toBe(label2);
  expect(await scale.textContent()).toBe(scaleBeforeMove);

  // Basemap switch reloads the style; the selection overlay must be re-added.
  await page.waitForTimeout(1200);
  await page.getByRole("button", { name: "Terrain", exact: true }).click();
  await page.waitForTimeout(1200);
  const after = await ivoryPixelCount(page, ".maplibregl-canvas");
  expect(after).toBeGreaterThan(before + 50);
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
  await openStudio(page);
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
  // M02-S4 + M01-S4: tiles come only from our API, by experiment id, with the HttpOnly session
  // cookie and no Authorization header. Registered after mockApp, so this route answers tiles first.
  const tileRequests: { url: string; auth: string | undefined; cookie: string | undefined }[] = [];
  await page.route("**/api/v1/processing-experiments/*/tiles/**", async (route) => {
    const h = await route.request().allHeaders();
    tileRequests.push({ url: route.request().url(), auth: h["authorization"], cookie: h["cookie"] });
    return route.fulfill({ contentType: "image/png", body: PNG_1PX, headers: { "Cache-Control": "private, no-store" } });
  });
  const allRequests: string[] = [];
  page.on("request", (r) => allRequests.push(r.url()));
  const appOrigin = new URL(test.info().project.use.baseURL ?? "").origin;
  await page.context().addCookies([{ name: "bso_session", value: "e2e-session", url: appOrigin, httpOnly: true, sameSite: "Lax" }]);
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: "Map", exact: true }).click();
  await expect(page.locator(".maplibregl-canvas")).toBeVisible();
  await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText("OpenStreetMap");
  await expect(page.getByText("AOI boundary shown.", { exact: false })).toBeVisible();
  await page.getByLabel(/Synthetic NDVI/).click();
  await expect.poll(() => tileRequests.length, { timeout: 15_000 }).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Zoom in" }).click();
  await page.getByRole("button", { name: "Zoom out" }).click();
  const origin = new URL(page.url()).origin;
  for (const t of tileRequests) {
    expect(t.url.startsWith(`${origin}/api/v1/processing-experiments/${expId}/tiles/`)).toBe(true);
    expect(t.auth).toBeUndefined();
    expect(t.cookie).toContain("bso_session=e2e-session");
  }
  expect(allRequests.filter((u) => /:8080|s3%3A|s3:\/\/|\/cog\//.test(u))).toEqual([]); // never the tiler or a raw object
  expect(errors).toEqual([]);
});

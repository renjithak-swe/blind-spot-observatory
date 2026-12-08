// M03-S1 (T30): selecting another area cancels the earlier discovery request, and a late answer
// for the earlier area is never shown for the current one. The area check comes from the server.
import { expect, test } from "@playwright/test";
import { mockApp } from "./fixtures";

const answer = (n: number) => ({ trace_id: "t", provider: "copernicus", provider_endpoint: "fixture",
  collection: "sentinel2_l2a", items: [], total_returned: n, total_matched: n, truncated: false, distinct_acquisitions: n, unknown_identity: 0 });

test("explore: a superseded discovery answer is cancelled and never shown", async ({ page }) => {
  await mockApp(page, {
    "POST /api/v1/aoi/validate": { geometry: {}, area_km2: 4.9, bbox: [0, 0, 0, 0], discovery: { eligible: true, max_km2: 25000 },
      analysis: { sentinel2_ndvi: { eligible: true, max_km2: 25 } } },
  });
  let calls = 0;
  const failed: string[] = [];
  page.on("requestfailed", (r) => { if (r.url().includes("/discovery/search")) failed.push(r.failure()?.errorText ?? ""); });
  await page.route("**/api/v1/discovery/search", async (route) => {
    calls += 1;
    if (calls === 1) {  // the first area's answer is slow and would say 7
      await new Promise((r) => setTimeout(r, 2500));
      return route.fulfill({ json: answer(7) }).catch(() => undefined);  // the page may have aborted it
    }
    return route.fulfill({ json: answer(3) });
  });

  await page.goto("/map");
  const canvas = page.locator(".maplibregl-canvas").first();
  await expect(canvas).toBeVisible();
  await page.waitForTimeout(500);
  await canvas.click({ position: { x: 300, y: 300 } });
  await expect.poll(() => calls).toBe(1);
  await canvas.click({ position: { x: 500, y: 300 } });
  await expect(page.getByText(/\b3 acquisitions/)).toBeVisible();
  await page.waitForTimeout(3000);  // past the slow answer
  await expect(page.getByText(/\b3 acquisitions/)).toBeVisible();
  await expect(page.getByText(/\b7 acquisitions/)).toHaveCount(0);
  expect(failed.length).toBe(1);  // the superseded request was cancelled in the browser
  await expect(page.getByTestId("aoi-scale")).toContainText("small enough for NDVI analysis");
});

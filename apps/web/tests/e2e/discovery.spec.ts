// M04 T02: the evidence-registering discovery panel defaults to Earth Search, and each provider
// failure reads as "nothing known", never as an empty area.
import { expect, test } from "@playwright/test";
import { INV_ID, mockApp, popupApi } from "./fixtures";

const CHECK = { geometry: {}, area_km2: 81.7, bbox: [0, 0, 0, 0], discovery: { eligible: true, max_km2: 25000 },
  analysis: { sentinel2_ndvi: { eligible: false, max_km2: 25 } } };

for (const [status, error, text] of [
  [504, "provider_timeout", /did not answer in time.*not an empty result/],
  [502, "provider_error", /returned an error.*not an empty result/],
  [422, "collection_not_supported", /collection is not offered/],
] as const) {
  test(`discovery ${error} is shown as its own state`, async ({ page }) => {
    await mockApp(page, { ...popupApi("x"), "GET /api/v1/discovery/providers": [], "POST /api/v1/aoi/validate": CHECK });
    const sent: string[] = [];
    await page.route("**/api/v1/discovery/search", (route) => {
      sent.push(route.request().postData() ?? "");
      return route.fulfill({ status, json: { detail: { error, message: "upstream detail" } } });
    });
    await page.goto(`/investigations/${INV_ID}`);
    await page.getByRole("button", { name: /^Observations/ }).click();
    await page.getByRole("button", { name: "Discover", exact: true }).click();
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(page.getByRole("alert")).toHaveText(text);
    await expect(page.getByText("[object Object]")).toHaveCount(0);
    expect(JSON.parse(sent[0]).provider).toBe("earth_search");
    expect(sent).toHaveLength(1);  // no fallback provider
  });
}

test("satellite basemap is labelled as undated and not evidence", async ({ page }) => {
  await mockApp(page, {});
  await page.goto("/map");
  await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText("Mixed dates, not evidence");
});

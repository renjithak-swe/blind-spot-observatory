// M03 (T24, partial): the place -> area flow works from the keyboard alone, and every control on
// the M03 pages has an accessible name. Contrast and screen-reader review are not automated here.
import { expect, test, type Page } from "@playwright/test";
import { mockApp, openStudio } from "./fixtures";

const PLACE = {
  results: [{ display_name: "Bellandur Lake, Bengaluru, Karnataka", lat: "12.9371", lon: "77.6720",
    boundingbox: ["12.9278", "12.9446", "77.6430", "77.6799"], osm_type: "relation", osm_id: 19751547 }],
  attribution: "© OpenStreetMap contributors", cached: false,
};
const CHECK = { geometry: {}, area_km2: 4.9, bbox: [0, 0, 0, 0], discovery: { eligible: true, max_km2: 25000 },
  analysis: { sentinel2_ndvi: { eligible: true, max_km2: 25 } } };
const DISCOVERY = { trace_id: "t", provider: "copernicus", provider_endpoint: "fixture", collection: "sentinel2_l2a",
  items: [], total_returned: 2, total_matched: 2 };

async function unnamedControls(page: Page): Promise<string[]> {
  return page.evaluate(() => [...document.querySelectorAll("button, a[href], input, select, textarea, [role=button]")]
    .filter((el) => {
      const h = el as HTMLElement;
      if (h.offsetParent === null && getComputedStyle(h).position !== "fixed") return false;  // not rendered
      const label = h.getAttribute("aria-label") || h.getAttribute("aria-labelledby") || h.getAttribute("title")
        || (h as HTMLInputElement).labels?.length || h.getAttribute("placeholder") || h.textContent?.trim();
      return !label;
    })
    .map((el) => el.outerHTML.slice(0, 120)));
}

test("keyboard only: search a place, choose it, read the area scale", async ({ page }) => {
  await mockApp(page, { "POST /api/v1/places/search": PLACE, "POST /api/v1/aoi/validate": CHECK,
    "POST /api/v1/discovery/search": DISCOVERY });
  await page.goto("/map");
  const search = page.getByRole("textbox", { name: "Place search" });
  await search.focus();
  await page.keyboard.type("Bellandur Lake");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("option").first()).toBeVisible();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("aoi-scale")).toContainText("4.9 km²");
  await expect(page.getByText(/\b2\+? scenes available/)).toBeVisible();
  expect(page.url()).toMatch(/\/map$/);
});

for (const path of ["/map", "/handoff"]) {
  test(`every visible control has an accessible name: ${path}`, async ({ page }) => {
    await mockApp(page, { "POST /api/v1/aoi/validate": CHECK, "POST /api/v1/discovery/search": DISCOVERY });
    await page.goto(path);
    await page.waitForTimeout(800);
    expect(await unnamedControls(page)).toEqual([]);
  });
}

test("every visible control has an accessible name: comparison studio", async ({ page }) => {
  await mockApp(page, { "POST /api/v1/aoi/validate": CHECK, "POST /api/v1/discovery/search": DISCOVERY });
  await openStudio(page);
  await page.waitForTimeout(800);
  expect(await page.locator("button").count()).toBeGreaterThan(3);  // the check is not vacuous
  expect(await unnamedControls(page)).toEqual([]);
});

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
  items: [], total_returned: 2, total_matched: 2, truncated: false, distinct_acquisitions: 2, unknown_identity: 0 };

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
  await expect(page.getByText(/\b2 acquisitions/)).toBeVisible();
  expect(page.url()).toMatch(/\/map$/);
});

const DRAFT = { geometry: { type: "Polygon", coordinates: [[[77.6, 12.9], [77.61, 12.9], [77.61, 12.91], [77.6, 12.91], [77.6, 12.9]]] },
  label: "Bellandur Lake", region: "Bengaluru", revision: 1, expires_at: "2026-12-08T12:15:00Z" };
const SIGNED_IN = { authenticated: true, methods: { oidc: false, dev: true }, csrf_token: "c", actor: { id: "a", display_name: "Researcher" } };

test("handoff states have named controls: guest sign-in, then restore or discard", async ({ page }) => {
  await mockApp(page, { "GET /api/v1/handoff": { ...DRAFT, status: "PENDING" } });
  await page.goto("/handoff");
  await expect(page.getByRole("button", { name: "Dev sign in" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Discard saved area" })).toBeVisible();
  expect(await unnamedControls(page)).toEqual([]);

  await mockApp(page, { "GET /api/v1/auth/session": SIGNED_IN, "GET /api/v1/handoff": { ...DRAFT, status: "BOUND" } });
  await page.goto("/handoff");
  await expect(page.getByRole("heading", { name: "Restore Bellandur Lake?" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Restore area" })).toBeVisible();
  expect(await unnamedControls(page)).toEqual([]);
});

for (const path of ["/map", "/handoff"]) {
  test(`every visible control has an accessible name: ${path}`, async ({ page }) => {
    await mockApp(page, { "POST /api/v1/aoi/validate": CHECK, "POST /api/v1/discovery/search": DISCOVERY });
    await page.goto(path);
    await page.waitForTimeout(800);
    expect(await unnamedControls(page)).toEqual([]);
  });
}

test("every visible control has an accessible name: place observatory", async ({ page }) => {
  await mockApp(page, { "POST /api/v1/aoi/validate": CHECK, "POST /api/v1/discovery/search": DISCOVERY });
  await openStudio(page);
  await page.waitForTimeout(800);
  expect(await page.locator("button").count()).toBeGreaterThan(3);  // the check is not vacuous
  expect(await unnamedControls(page)).toEqual([]);
});

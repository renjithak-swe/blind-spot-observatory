// Screen 02 (Map and Area Selection), D-VS-1 slice B: keyboard coordinate entry (set, move, resize),
// refusal without repair, the observation period, touch drag, the footprints layer, honest sources,
// and the explicit hand-over to the Place Observatory with no geometry in the URL.
import { expect, test, type Page, type Request } from "@playwright/test";
import { mockApp } from "./fixtures";

const FOOT = { type: "Polygon", coordinates: [[[77.5, 12.8], [77.8, 12.8], [77.8, 13.0], [77.5, 13.0], [77.5, 12.8]]] };
const DISCOVERY = {
  trace_id: "t", provider: "earth_search", provider_endpoint: "https://e", collection: "sentinel-2-c1-l2a",
  items: [{ provider_id: "earth_search", collection_id: "sentinel-2-c1-l2a", provider_item_id: "S2A_1", acquired_at: "2026-11-23T05:20:00Z",
    acquisition_key: "k1", platform: { name: "platform", value: "sentinel-2a", status: "OK", source: "x" },
    instrument: { name: "instruments", value: "msi", status: "OK", source: "x" }, scene_cloud_cover: { name: "eo:cloud_cover", value: 3, status: "OK", source: "x" },
    intersects_aoi: { name: "intersects", value: true, status: "OK", source: "x" }, footprint: FOOT, assets: [], asset_availability: "NOT_CHECKED" }],
  total_returned: 1, total_matched: 1, truncated: false, outcome: "complete", cloud_filter: "not_requested", distinct_acquisitions: 1, unknown_identity: 0,
};

function discoveryBodies(page: Page): Array<Record<string, any>> {
  const out: Array<Record<string, any>> = [];
  page.on("request", (r: Request) => { if (r.url().endsWith("/api/v1/discovery/search")) out.push(r.postDataJSON()); });
  return out;
}

async function openMap(page: Page) {
  await mockApp(page, { "POST /api/v1/discovery/search": DISCOVERY });
  await page.goto("/map");
  await expect(page.locator(".maplibregl-canvas")).toBeVisible();
  await page.waitForTimeout(500);
}

test("coordinates by keyboard: set, refuse invalid input unchanged, resize by radius", async ({ page }) => {
  const bodies = discoveryBodies(page);
  await openMap(page);
  const summary = page.getByText("Enter coordinates instead");
  await summary.focus();
  await page.keyboard.press("Enter");
  const form = page.getByRole("form", { name: "Area by coordinates" });
  for (const [l, v] of [["North (lat)", "12.95"], ["South (lat)", "12.90"], ["West (lon)", "77.60"], ["East (lon)", "77.66"]]) {
    await form.getByLabel(l).fill(v);
  }
  await form.getByLabel("East (lon)").press("Enter");
  await expect(page.getByTestId("area-origin")).toContainText("User-defined area");
  await expect.poll(() => bodies.at(-1)?.aoi.coordinates[0][0]).toEqual([77.6, 12.9]);

  // South above north: refused with a reason; the area is not changed or repaired.
  await form.getByLabel("South (lat)").fill("13.5");
  await form.getByRole("button", { name: "Set area" }).click();
  await expect(form.getByRole("alert")).toHaveText(/South must be less than north/);
  expect(bodies.at(-1)?.aoi.coordinates[0][0]).toEqual([77.6, 12.9]);

  // Centre and radius: a 5 km radius gives a ~10 km square around the centre.
  await form.getByLabel("Centre and radius").check();
  await form.getByLabel("Radius km").fill("5");
  await form.getByRole("button", { name: "Set area" }).click();
  await expect.poll(() => {
    const ring = bodies.at(-1)?.aoi.coordinates[0];
    return ring ? Math.round((ring[2][1] - ring[0][1]) * 111.32) : 0;
  }).toBe(10);
});

test("observation period: invalid order refused, confirmation carries the area to the Place Observatory", async ({ page }) => {
  const bodies = discoveryBodies(page);
  await openMap(page);
  await page.locator(".maplibregl-canvas").click({ position: { x: 400, y: 300 } });
  await page.getByRole("textbox", { name: "From", exact: true }).fill("2026-06-01");
  await page.getByRole("textbox", { name: "To", exact: true }).fill("2026-05-01");
  await expect(page.getByRole("alert")).toHaveText(/before the start/);
  await expect(page.getByRole("button", { name: "Explore this area" }).last()).toBeDisabled();
  await page.getByRole("textbox", { name: "To", exact: true }).fill("2026-08-31");
  await expect.poll(() => bodies.at(-1)?.datetime).toEqual({ start: "2026-06-01T00:00:00Z", end: "2026-08-31T23:59:59Z" });
  await expect(page.getByText("Radar, Landsat, weather and ground sources are not connected.")).toBeVisible();
  await page.getByRole("button", { name: "Explore this area" }).last().click();
  await expect(page).toHaveURL(/\/explore\/place$/);
});

test("Layers: scene footprints come from the discovery answer", async ({ page }) => {
  await openMap(page);
  await page.locator(".maplibregl-canvas").click({ position: { x: 400, y: 300 } });
  await page.getByRole("button", { name: "Layers" }).click();
  const toggle = page.getByRole("checkbox", { name: /Scene footprints/ });
  await expect(page.locator("#layers-menu")).toContainText("(1)");
  await toggle.check();
  await expect(toggle).toBeChecked();
});

test.describe("touch", () => {
  test.use({ hasTouch: true });
  test("one-finger drag moves the box and makes it a user-defined area", async ({ page }) => {
    await openMap(page);
    await page.getByPlaceholder(/Search a city/).fill("");
    await page.locator(".maplibregl-canvas").click({ position: { x: 400, y: 300 } });
    await page.waitForTimeout(1200);  // fitBounds animation
    const label = page.getByTestId("area-origin").locator("..").locator("div").first();
    const before = await label.textContent();
    const box = (await page.locator(".maplibregl-canvas").boundingBox())!;
    const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
    const cdp = await page.context().newCDPSession(page);
    const touch = (type: string, x?: number, y?: number) => cdp.send("Input.dispatchTouchEvent",
      { type, touchPoints: x === undefined ? [] : [{ x, y }] });
    await touch("touchStart", cx, cy);
    for (let i = 1; i <= 8; i++) await touch("touchMove", cx + 15 * i, cy + 5 * i);
    await touch("touchEnd");
    await expect.poll(() => label.textContent()).not.toBe(before);
    await expect(page.getByTestId("area-origin")).toContainText("User-defined area");
  });
});

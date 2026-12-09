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
  await expect(page.locator("#layers-menu").getByRole("status")).toContainText("Each outline is one whole scene");  // not a silent toggle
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

test("zooming in or panning away never loses the area: a prompt brings it back", async ({ page }) => {
  await openMap(page);
  await page.locator(".maplibregl-canvas").click({ position: { x: 400, y: 300 } });
  await page.waitForTimeout(1200);  // fitBounds animation
  await expect(page.getByRole("button", { name: "Show the area" })).toHaveCount(0);  // framed: edges are visible
  for (let i = 0; i < 3; i++) { await page.getByTitle("Zoom in").click(); await page.waitForTimeout(500); }
  await expect(page.getByText("You are zoomed inside your selected area.")).toBeVisible();
  await page.getByRole("button", { name: "Show the area" }).click();
  await expect(page.getByRole("button", { name: "Show the area" })).toHaveCount(0);
});

async function canvasBox(page: Page) {
  const b = (await page.locator(".maplibregl-canvas").first().boundingBox())!;
  return { ...b, cx: b.x + b.width / 2, cy: b.y + b.height / 2 };
}

test("draw polygon: click points, close the shape, and scene search and hand-over use that exact shape", async ({ page }) => {
  const bodies = discoveryBodies(page);
  await openMap(page);
  const c = await canvasBox(page);
  await page.getByRole("button", { name: "Draw polygon" }).click();
  await expect(page.getByText("Click on the map to place the first corner")).toBeVisible();
  // an L-shaped, five-point outline: not a rectangle
  const pts = [[-150, -100], [150, -100], [150, 40], [-40, 40], [-40, 120]];
  for (const [dx, dy] of pts) await page.mouse.click(c.cx + dx, c.cy + dy);
  await expect(page.getByText("5 points placed.")).toBeVisible();
  await page.getByRole("button", { name: "Finish shape" }).click();
  await expect(page.getByTestId("area-origin")).toContainText("Drawn polygon");
  await expect.poll(() => bodies.at(-1)?.aoi?.coordinates?.[0]?.length).toBe(6);  // 5 corners, closed
  await page.getByRole("button", { name: "Explore this area" }).last().click();
  await expect(page).toHaveURL(/\/explore\/place$/);
  await expect(page.getByText("Drawn polygon").first()).toBeVisible();
  await expect.poll(() => bodies.at(-1)?.aoi?.coordinates?.[0]?.length).toBe(6);  // the same exact shape, not its bounding box
});

test("a polygon whose edges cross is refused with the reason and nothing is selected", async ({ page }) => {
  await openMap(page);
  const c = await canvasBox(page);
  await page.getByRole("button", { name: "Draw polygon" }).click();
  for (const [dx, dy] of [[-100, -100], [100, 100], [100, -100], [-100, 100]]) await page.mouse.click(c.cx + dx, c.cy + dy);  // a bow tie
  await page.getByRole("button", { name: "Finish shape" }).click();
  await expect(page.getByRole("alert")).toContainText("cross each other");
  await expect(page.getByTestId("area-origin")).toHaveCount(0);  // nothing was selected
  await page.getByRole("button", { name: "Undo point" }).click();
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(page.getByRole("group", { name: "Draw polygon" })).toHaveCount(0);
});

test("the rectangle can be resized by dragging a side handle", async ({ page }) => {
  await openMap(page);
  const c = await canvasBox(page);
  await page.mouse.click(c.cx, c.cy);
  await page.waitForTimeout(1500);  // fitBounds animation: the box now fills the view minus 60 px padding
  const km2 = async () => Number((await page.getByTestId("area-origin").textContent())!.match(/([\d.]+) km²/)![1]);
  const before = await km2();
  // The square (in degrees) fills the view height minus 60 px padding; at 22° N it is cos(22°) as wide as it is tall.
  const east = { x: c.cx + ((c.height - 120) * Math.cos((22 * Math.PI) / 180)) / 2, y: c.cy };
  await page.mouse.move(east.x, east.y);
  await page.mouse.down();
  await page.mouse.move(east.x - 60, east.y, { steps: 6 });  // pull the east side inward
  await page.mouse.up();
  await expect.poll(km2).toBeLessThan(before * 0.9);
});

test("a drawn polygon's corner can be dragged; a drag that makes the edges cross is refused and put back", async ({ page }) => {
  await openMap(page);
  const c = await canvasBox(page);
  await page.getByRole("button", { name: "Draw polygon" }).click();
  for (const [dx, dy] of [[-120, -100], [120, -100], [120, 100], [-120, 100]]) await page.mouse.click(c.cx + dx, c.cy + dy);
  await page.getByRole("button", { name: "Finish shape" }).click();
  await expect(page.getByTestId("area-origin")).toContainText("Drawn polygon");
  const km2 = async () => Number((await page.getByTestId("area-origin").textContent())!.match(/([\d.]+) km²/)![1]);
  const before = await km2();
  const drag = async (from: [number, number], to: [number, number]) => {
    await page.mouse.move(c.cx + from[0], c.cy + from[1]);
    await page.mouse.down();
    await page.mouse.move(c.cx + to[0], c.cy + to[1], { steps: 6 });
    await page.mouse.up();
  };
  await drag([120, 100], [60, 160]);  // a valid reshape: the lower-right corner moves
  await expect.poll(km2).not.toBe(before);
  const reshaped = await km2();
  await drag([60, 160], [-200, 20]);  // past the left side: the outline would cross itself
  await expect(page.getByRole("alert")).toContainText("The point was put back.");
  await expect.poll(km2).toBe(reshaped);
});

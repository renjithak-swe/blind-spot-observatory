// M03-S1 (A04, T31): place search goes through the BSO broker on explicit submit only, never to a
// geocoder from the browser, and the chosen place travels to the map without entering any URL.
import { expect, test } from "@playwright/test";
import { mockApp, nonBasemapHosts } from "./fixtures";

const PLACE = {
  results: [{ display_name: "Bellandur Lake, Bengaluru", lat: "12.9371", lon: "77.6720",
    boundingbox: ["12.9278", "12.9446", "77.6430", "77.6799"], osm_type: "relation", osm_id: 19751547 }],
  attribution: "© OpenStreetMap contributors", cached: false,
};

test("welcome search: broker on Enter only, attribution, no geometry in the URL", async ({ page }) => {
  const rec = await mockApp(page, { "POST /api/v1/places/search": PLACE });
  const bodies: string[] = [];
  page.on("request", (r) => { if (r.url().includes("/api/v1/places/search")) bodies.push(r.postData() ?? ""); });

  await page.goto("/");
  const box = page.getByPlaceholder("Search a city, lake, forest or river…");
  await box.fill("Bellandur Lake");
  await page.waitForTimeout(600);  // longer than any old debounce: typing alone must send nothing
  expect(bodies).toEqual([]);
  await box.press("Enter");
  const option = page.getByRole("option", { name: /Bellandur Lake/ });
  await expect(option).toBeVisible();
  await expect(page.getByText("© OpenStreetMap contributors")).toBeVisible();
  expect(bodies).toEqual([JSON.stringify({ q: "Bellandur Lake" })]);

  await option.getByRole("button").click();
  await expect(page).toHaveURL(/\/map$/);  // no bbox, label or query in the URL
  await expect(page.locator(".maplibregl-canvas").first()).toBeVisible();
  expect(nonBasemapHosts(rec.external)).toEqual([]);  // nothing went to nominatim or any geocoder
});

test("an unknown landmark shows the nearby locality, says it is not an exact match, and starts with a small area", async ({ page }) => {
  await mockApp(page, { "POST /api/v1/places/search": { ...PLACE, matched_query: "belathur" } });
  await page.goto("/");
  const box = page.getByPlaceholder("Search a city, lake, forest or river…");
  await box.fill("whitestone landmark belathur");
  await box.press("Enter");
  await expect(page.getByRole("status").filter({ hasText: "No exact match" })).toContainText("“belathur”");
  await page.getByRole("option", { name: /Bellandur Lake/ }).getByRole("button").click();
  await expect(page).toHaveURL(/\/map$/);
  // the place's own extent is not the area: a small default square around its centre is (radius about 2.2 km, 0.02 degrees)
  await page.getByText("Enter coordinates instead").click();
  await page.getByRole("form", { name: "Area by coordinates" }).getByLabel("Centre and radius").check();
  await expect(page.getByLabel("Radius km")).toHaveValue("2.23");
});

test("the observation period defaults to the last 5 days", async ({ page }) => {
  await mockApp(page, {});
  await page.goto("/map");
  const iso = (d: Date) => d.toISOString().slice(0, 10);
  await expect(page.getByRole("textbox", { name: "From", exact: true })).toHaveValue(iso(new Date(Date.now() - 5 * 864e5)));
  await expect(page.getByRole("textbox", { name: "To", exact: true })).toHaveValue(iso(new Date()));
});

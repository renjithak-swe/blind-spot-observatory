// M02-S1A security regressions: C5 (annotation popup XSS) and the thumbnail origin policy.
// Real app, real MapLibre map and popup; only the HTTP API is replaced by synthetic fixtures.
// No real participant data. Every non-local request is recorded and blocked (or, for the one
// approved thumbnail host, answered locally), so the tests never reach the internet.
import { expect, test, type Page } from "@playwright/test";

const INV_ID = "00000000-0000-4000-8000-000000000001";
const APPROVED_HOST = "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com";
// Constant basemap tile hosts in the app (not data-driven); requests to them are blocked here.
const BASEMAP_HOSTS = new Set(["tile.openstreetmap.org", "server.arcgisonline.com"]);
const nonBasemapHosts = (urls: string[]) => [...new Set(urls.map((u) => new URL(u).hostname))].filter((h) => !BASEMAP_HOSTS.has(h));
const PNG_1PX = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
  "base64",
);

// Square around the map's default centre (InvestigationMap: [77.6478, 12.9153], zoom 12),
// large enough to sit under the centre of the map canvas.
const SQUARE = JSON.stringify({
  type: "Polygon",
  coordinates: [[[77.60, 12.87], [77.70, 12.87], [77.70, 12.96], [77.60, 12.96], [77.60, 12.87]]],
});

interface Recorded { external: string[]; unmocked: string[]; dialogs: string[] }

function annotation(description: string, epistemic_class = "SITUATED") {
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

const investigation = {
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

async function mockApp(page: Page, api: Record<string, unknown>): Promise<Recorded> {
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

function popupApi(description: string, epistemic_class?: string) {
  return {
    [`GET /api/v1/investigations/${INV_ID}`]: investigation,
    [`GET /api/v1/investigations/${INV_ID}/evidence`]: [],
    [`GET /api/v1/investigations/${INV_ID}/questions`]: { original: [], alternatives: [] },
    [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [],
    // Requested by the overview tab; empty is a valid state for each.
    [`GET /api/v1/investigations/${INV_ID}/limitations`]: [],
    [`GET /api/v1/investigations/${INV_ID}/comparison-assessments`]: [],
    [`GET /api/v1/investigations/${INV_ID}/proposals`]: [],
    [`GET /api/v1/investigations/${INV_ID}/claims`]: [],
    [`GET /api/v1/investigations/${INV_ID}/annotations`]: [annotation(description, epistemic_class)],
  };
}

async function openPopup(page: Page) {
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: "Map", exact: true }).click();
  const canvas = page.locator(".maplibregl-canvas");
  await expect(canvas).toBeVisible();
  await expect(page.getByText("1 spatial annotation(s) shown.")).toBeVisible();
  // The annotation layer is added on the map's load event; retry the click until the popup opens.
  const popup = page.locator(".maplibregl-popup-content");
  await expect(async () => {
    await canvas.click({ position: await canvasCentre(page) });
    await expect(popup).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: 20_000 });
  return popup;
}

async function canvasCentre(page: Page) {
  const box = await page.locator(".maplibregl-canvas").boundingBox();
  if (!box) throw new Error("map canvas has no box");
  return { x: box.width / 2, y: box.height / 2 };
}

const XSS = [
  `<img src=x onerror="window.__xss='img'">`,
  `<script>window.__xss='script'</script>`,
  `<svg onload="window.__xss='svg'"></svg><a href="javascript:window.__xss='a'">click</a>`,
  `</p><iframe srcdoc="<script>parent.__xss='iframe'</script>"></iframe>`,
];

for (const payload of XSS) {
  test(`@lifecycle C5: contributor HTML renders as inert text: ${payload.slice(0, 24)}`, async ({ page }) => {
    const rec = await mockApp(page, popupApi(payload, `<b onmouseover="window.__xss='class'">X</b>`));
    const popup = await openPopup(page);
    const description = popup.locator(".annotation-popup__description");
    await expect(description).toHaveText(payload);
    await expect(popup.locator(".annotation-popup__class")).toHaveText(`<b onmouseover="window.__xss='class'">X</b>`);
    expect(await popup.locator("img, script, svg, iframe, a, b").count()).toBe(0);
    await popup.hover();
    await page.waitForTimeout(300); // give any injected handler a chance to fire
    expect(await page.evaluate(() => (window as unknown as { __xss?: string }).__xss)).toBeUndefined();
    expect(rec.dialogs).toEqual([]);
    expect(rec.unmocked).toEqual([]);
    expect(nonBasemapHosts(rec.external)).toEqual([]);
  });
}

test("legitimate text stays readable: unicode, special characters, multiline", async ({ page }) => {
  const text = "Flooding near Bellandur — ಬೆಳ್ಳಂದೂರು 🌊\nLine 2: a < b && c > d \"quoted\" 'single' 50% of AOI\n\n  indented line";
  await mockApp(page, popupApi(text));
  const popup = await openPopup(page);
  const description = popup.locator(".annotation-popup__description");
  expect(await description.evaluate((el) => el.textContent)).toBe(text);
  expect(await description.evaluate((el) => getComputedStyle(el).whiteSpace)).toBe("pre-wrap");
  await expect(popup.locator(".annotation-popup__type")).toHaveText("SPATIAL");
  await expect(popup.locator(".annotation-popup__class")).toHaveText("SITUATED");
  // Map interaction still works: the popup closes and the map stays interactive.
  await page.locator(".maplibregl-popup-close-button").click();
  await expect(popup).toHaveCount(0);
  await page.getByRole("button", { name: "Zoom in" }).click();
  await expect(page.locator(".maplibregl-canvas")).toBeVisible();
});

test("@lifecycle one popup per click, also after the map remounts (and under StrictMode in dev)", async ({ page }) => {
  await mockApp(page, popupApi("Synthetic lifecycle note"));
  const popup = await openPopup(page);
  await expect(popup).toHaveCount(1);
  await page.locator(".maplibregl-popup-close-button").click();
  // Unmount the map (other tab) and mount it again: handlers must not stack or leak.
  for (let i = 0; i < 2; i++) {
    await page.getByRole("button", { name: "Overview", exact: true }).click();
    await expect(page.locator(".maplibregl-canvas")).toHaveCount(0);
    await page.getByRole("button", { name: "Map", exact: true }).click();
  }
  await expect(page.locator(".maplibregl-canvas")).toHaveCount(1);
  const again = page.locator(".maplibregl-popup-content");
  await expect(async () => {
    await page.locator(".maplibregl-canvas").click({ position: await canvasCentre(page) });
    await expect(again.first()).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: 20_000 });
  await page.waitForTimeout(300);
  await expect(again).toHaveCount(1);
  await expect(again.locator(".annotation-popup__description")).toHaveText("Synthetic lifecycle note");
});

for (const [name, text] of [["empty", ""], ["whitespace-only", "   \n  "]]) {
  test(`${name} description shows an explicit placeholder`, async ({ page }) => {
    await mockApp(page, popupApi(text));
    const popup = await openPopup(page);
    await expect(popup.locator(".annotation-popup__description--empty")).toHaveText("No description provided");
  });
}

// ---- Thumbnail origin policy (thumbnailPolicy.ts) ----

function candidate(provider_id: string, id: string, href: string) {
  return {
    provider_id,
    collection_id: "sentinel2_l2a",
    provider_item_id: id,
    acquired_at: "2024-03-28T05:18:56Z",
    platform: { name: "platform", value: "sentinel-2a", status: "PRESENT", source: "fixture" },
    instrument: { name: "instrument", value: "msi", status: "PRESENT", source: "fixture" },
    scene_cloud_cover: { name: "eo:cloud_cover", value: 3.2, status: "PRESENT", source: "fixture" },
    intersects_aoi: { name: "intersects_aoi", value: true, status: "PRESENT", source: "fixture" },
    footprint: null,
    assets: [{ key: "thumbnail", href, media_type: "image/jpeg", roles: ["thumbnail"] }],
    asset_availability: "UNVERIFIED",
  };
}

const APPROVED = `https://${APPROVED_HOST}/sentinel-2-c1-l2a/43/P/GQ/2024/3/S2A_T43PGQ_20240328T051856_L2A/L2A_PVI.jpg`;
const REJECTED: Array<[string, string]> = [
  ["copernicus", "https://catalogue.dataspace.copernicus.eu/odata/v1/Assets(x)/$value"],
  ["earth_search", `https://${APPROVED_HOST}.evil.example/a.jpg`],
  ["earth_search", `http://${APPROVED_HOST}/a.jpg`],
  ["earth_search", `https://user:pw@${APPROVED_HOST}/a.jpg`],
  ["earth_search", `https://${APPROVED_HOST}:8443/a.jpg`],
  ["earth_search", "javascript:alert(1)"],
  ["earth_search", "not a url"],
  ["unknown_provider", APPROVED],
];

test("thumbnails: only the approved origin is requested, with no referrer", async ({ page }) => {
  const items = [
    candidate("earth_search", "S2A_APPROVED", APPROVED),
    ...REJECTED.map(([p, href], i) => candidate(p, `S2A_REJECTED_${i}`, href)),
  ];
  const rec = await mockApp(page, {
    ...popupApi("x"),
    "GET /api/v1/discovery/providers": [],
    "POST /api/v1/discovery/search": {
      trace_id: "t", provider: "earth_search", provider_endpoint: "fixture", collection: "sentinel2_l2a",
      items, total_returned: items.length,
    },
  });
  const thumbRequests: Array<{ url: string; referer: string | undefined }> = [];
  page.on("request", (r) => {
    if (r.resourceType() === "image" && !r.url().startsWith("http://127.0.0.1")) {
      thumbRequests.push({ url: r.url(), referer: r.headers()["referer"] });
    }
  });

  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: /^Observations/ }).click();
  await page.getByRole("button", { name: "Discover", exact: true }).click();
  await page.getByRole("button", { name: "Search", exact: true }).click();

  const img = page.getByRole("img", { name: /scene 2024-03-28/ });
  await expect(img).toHaveCount(1);
  await expect(img).toHaveAttribute("src", APPROVED);
  await expect(img).toHaveAttribute("referrerpolicy", "no-referrer");
  await expect(img).toHaveJSProperty("complete", true);
  await expect(page.getByRole("img", { name: "Thumbnail unavailable" })).toHaveCount(REJECTED.length);

  expect(thumbRequests.map((r) => r.url)).toEqual([APPROVED]);
  expect(thumbRequests[0].referer).toBeUndefined();
  expect(nonBasemapHosts(rec.external)).toEqual([APPROVED_HOST]);
});

test("comparison studio thumbnails: same policy, no rejected requests, no referrer", async ({ page }) => {
  const items = [
    candidate("earth_search", "S2A_APPROVED", APPROVED),
    ...REJECTED.map(([p, href], i) => candidate(p, `S2A_REJECTED_${i}`, href)),
  ];
  const rec = await mockApp(page, {
    "POST /api/v1/discovery/search": {
      trace_id: "t", provider: "copernicus", provider_endpoint: "fixture", collection: "sentinel2_l2a",
      items, total_returned: items.length,
    },
  });
  const thumbRequests: Array<{ url: string; referer: string | undefined }> = [];
  page.on("request", (r) => {
    if (r.resourceType() === "image" && !r.url().startsWith("http://127.0.0.1")) {
      thumbRequests.push({ url: r.url(), referer: r.headers()["referer"] });
    }
  });

  await page.goto("/explore/compare?w=77.60&s=12.87&e=77.70&n=12.96&label=Synthetic");
  const imgs = page.locator(`img[src^="https://"]`);
  await expect(imgs.first()).toBeVisible();
  for (const img of await imgs.all()) {
    await expect(img).toHaveAttribute("src", APPROVED);
    await expect(img).toHaveAttribute("referrerpolicy", "no-referrer");
  }
  expect(await page.getByRole("img", { name: "Thumbnail unavailable" }).count()).toBeGreaterThanOrEqual(REJECTED.length);
  expect(thumbRequests.length).toBeGreaterThan(0);
  for (const r of thumbRequests) {
    expect(r.url).toBe(APPROVED);
    expect(r.referer).toBeUndefined();
  }
  expect(nonBasemapHosts(rec.external)).toEqual([APPROVED_HOST]);
});

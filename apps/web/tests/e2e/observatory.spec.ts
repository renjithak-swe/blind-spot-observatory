// Screen 03 Place Observatory (D-VS-1 slice C, D-M04-7): what the catalogue holds for the area,
// stated honestly. Failure ≠ no scenes, capped ≠ complete, not connected ≠ nothing observed,
// nothing saved without an explicit action.
import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import { APPROVED_HOST, INV_ID, mockApp, openStudio } from "./fixtures";

const PASSPORT = JSON.parse(readFileSync(new URL("../../../api/tests/fixtures/passport_contract.json", import.meta.url), "utf8"));
const CANDIDATE_PASSPORT = { ...PASSPORT, provenance: { ...PASSPORT.provenance, registered: false, note: "Not registered: read live from the provider" } };
const THUMB = `https://${APPROVED_HOST}/sentinel-2-c1-l2a/43/P/GQ/2026/11/x/L2A_PVI.jpg`;
const SIGNED_IN = { authenticated: true, methods: { oidc: false, dev: true }, csrf_token: "c", actor: { id: "a", display_name: "Researcher" } };

function item(id: string, acquired_at: string, acquisition_key: string | null, cloud: number | null = 12) {
  const field = (name: string, value: unknown) => ({ name, value, status: value == null ? "UNKNOWN" : "PRESENT", source: "fixture" });
  return {
    provider_id: "earth_search", collection_id: "sentinel2_l2a_collection1", provider_item_id: id, acquired_at, acquisition_key,
    platform: field("platform", "sentinel-2a"), instrument: field("instruments", "msi"),
    scene_cloud_cover: field("eo:cloud_cover", cloud), intersects_aoi: field("intersects_aoi", true),
    footprint: { type: "Polygon", coordinates: [[[77.5, 12.8], [77.8, 12.8], [77.8, 13.0], [77.5, 13.0], [77.5, 12.8]]] },
    assets: [{ key: "thumbnail", href: THUMB, media_type: "image/jpeg", roles: ["thumbnail"] }],
    asset_availability: "UNVERIFIED",
  };
}

// Two tiles of one acquisition, one other acquisition, one record with unknown identity.
const ITEMS = [
  item("S2A_T43PGQ_20261123", "2026-11-23T05:20:47Z", "S2A|2026-11-23T05:20:47Z"),
  item("S2A_T43PGP_20261123", "2026-11-23T05:20:47Z", "S2A|2026-11-23T05:20:47Z"),
  item("S2A_T43PGQ_20261113", "2026-11-13T05:20:47Z", "S2A|2026-11-13T05:20:47Z", null),
  item("S2A_UNKNOWN_20261103", "2026-11-03T05:20:47Z", null),
];
const discovery = (over: Record<string, unknown> = {}) => ({
  trace_id: "t", provider: "earth_search", provider_endpoint: "fixture", collection: "sentinel2_l2a_collection1",
  items: ITEMS, total_returned: 4, total_matched: 4, truncated: false, outcome: "complete", cloud_filter: "not_requested",
  distinct_acquisitions: 3, unknown_identity: 1, ...over,
});

function apiCalls(page: Page): string[] {
  const calls: string[] = [];
  page.on("request", (r) => { if (new URL(r.url()).pathname.startsWith("/api/")) calls.push(`${r.method()} ${new URL(r.url()).pathname}`); });
  return calls;
}

test("a failed search is not 'no scenes'", async ({ page }) => {
  await mockApp(page, {});
  await page.route("**/api/v1/discovery/search", (r) => r.fulfill({ status: 504, json: { detail: { error: "provider_timeout" } } }));
  await openStudio(page);
  await expect(page.getByRole("alert")).toContainText("Discovery unavailable: this is not the same as no scenes.");
  await expect(page.getByRole("alert")).toContainText("did not answer in time");
  await expect(page.getByText(/possible observation gap/)).toHaveCount(0);
  await expect(page.getByText("Search failed: coverage of this area is unknown.")).toBeVisible();
});

test("a capped search says it is incomplete; unconnected sources say they were not searched", async ({ page }) => {
  const m = (id: string, label: string, availability: string, pathway: string) => ({ id, label, availability, pathway });
  await mockApp(page, { "POST /api/v1/discovery/search": discovery({ truncated: true, outcome: "truncated", total_matched: null }),
    // registry-derived source list (G18): not a hard-coded array
    "GET /api/v1/ways-of-knowing": { all_methods: [m("optical_multispectral", "Optical satellite imagery (Sentinel-2)", "connected", "remote_sensing"),
      m("sar_radar", "Radar satellite imagery (Sentinel-1)", "not_connected", "remote_sensing"), m("landsat_optical", "Landsat optical imagery", "not_connected", "remote_sensing"),
      m("field_water_sampling", "Field water sampling", "needs_fieldwork", "field_measurement"), m("situated_knowledge", "Situated knowledge", "participation", "situated")] } });
  await openStudio(page);
  await expect(page.getByRole("status").filter({ hasText: "capped at 100" })).toContainText("this list is incomplete");
  await expect(page.getByText("at least 3 acquisitions")).toBeVisible();
  await expect(page.locator("li", { hasText: "Field water sampling" }).first()).toContainText("needs fieldwork: not a catalogue source");
  await expect(page.locator("li", { hasText: "Situated knowledge" })).toHaveCount(0);  // not an observation source
  await expect(page.locator("li", { hasText: "Radar satellite imagery" })).toHaveCount(0);  // one radar row, with its own search result
  await expect(page.getByTestId("radar-source")).toContainText("scenes");
  await expect(page.locator("li", { hasText: "Landsat optical imagery" })).toHaveCount(0);  // one Landsat row, with its own search result
  await expect(page.getByTestId("landsat-source")).toContainText("scenes");
});

test("acquisitions are grouped, the ribbon is keyboard-selectable, the table is the text equivalent", async ({ page }) => {
  await mockApp(page, { "POST /api/v1/discovery/search": discovery(), "POST /api/v1/discovery/passport": CANDIDATE_PASSPORT });
  await openStudio(page);
  await expect(page.getByText("2 scene records", { exact: false })).toBeVisible();
  await expect(page.getByText("identity unknown").first()).toBeVisible();
  await expect(page.getByText("scene cloud not reported")).toBeVisible();
  // No cloud average or area claim from scene cloud cover.
  await expect(page.getByText(/average cloud/i)).toHaveCount(0);

  const node = page.getByRole("listitem").getByRole("button", { name: /23 Nov 2026/ });
  await node.focus();
  await page.keyboard.press("Enter");
  await expect(node).toHaveAttribute("aria-pressed", "true");
  const card = page.getByRole("region", { name: "Selected observation" });
  await expect(card).toContainText("Provider quicklook: whole scene, display only, not evidence");
  await expect(card).toContainText("scene-wide, not this area");
  await expect(card.locator("img")).toHaveAttribute("referrerpolicy", "no-referrer");

  // Candidate passport: read for the selected acquisition only, never registered.
  await expect(page.locator(".passport-row", { hasText: "Processing baseline" })).toContainText("05.13");
  await expect(page.locator(".passport-row", { hasText: "Registration" })).toContainText("Not registered");

  await page.getByRole("button", { name: "Show as table" }).click();
  const table = page.getByRole("table");
  await expect(table.getByRole("row")).toHaveCount(4);  // header + 3 acquisitions
  await expect(table).toContainText("Scene cloud (scene-wide)");
});

test("compare needs at least two acquisitions; saving is explicit and opens the Blind Spot Explorer", async ({ page }) => {
  const calls = apiCalls(page);
  await mockApp(page, {
    "GET /api/v1/auth/session": SIGNED_IN,
    "POST /api/v1/discovery/search": discovery(),
    "POST /api/v1/investigations": { investigation_id: INV_ID, created_at: "2026-12-09T00:00:00Z" },
    [`POST /api/v1/investigations/${INV_ID}/aoi`]: { aoi_id: "a1", version_number: 1 },
  });
  await openStudio(page);
  const compare = page.getByRole("button", { name: "Compare observations →" });
  await expect(compare).toBeDisabled();
  await expect(page.getByText("Tick 2 to 8 acquisitions to compare (0 of 8 chosen).")).toBeVisible();
  const boxes = page.getByRole("checkbox", { name: /^Compare / });
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await expect(boxes.nth(2)).toBeEnabled();  // up to eight may be chosen
  await expect(compare).toBeEnabled();

  expect(calls.filter((c) => c.startsWith("POST /api/v1/investigations"))).toEqual([]);  // nothing saved yet
  await page.getByLabel("Your question (optional)").fill("Did the lake shrink?");
  const created = page.waitForRequest((r) => r.method() === "POST" && new URL(r.url()).pathname === "/api/v1/investigations");
  await page.getByRole("button", { name: "Save this area as an investigation" }).click();
  expect((await created).postDataJSON().questions).toEqual(["Did the lake shrink?"]);
  await page.getByRole("link", { name: "Open Blind Spot Explorer →" }).click();
  await expect(page).toHaveURL(new RegExp(`/investigations/${INV_ID}/blind-spots$`));
});

test("Comparison Studio: observations side by side, quantitative comparison disabled with its reason, no auto-save", async ({ page }) => {
  const calls = apiCalls(page);
  await mockApp(page, { "POST /api/v1/discovery/search": discovery(), "POST /api/v1/discovery/passport": CANDIDATE_PASSPORT });
  await openStudio(page);
  const boxes = page.getByRole("checkbox", { name: /^Compare / });
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await page.getByRole("button", { name: "Compare observations →" }).click();
  await expect(page).toHaveURL(/\/explore\/compare$/);
  await expect(page.getByRole("heading", { name: "Comparison Studio" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Observation A" })).toContainText("23 Nov 2026");
  await expect(page.getByRole("region", { name: "Observation B" })).toContainText("13 Nov 2026");
  await expect(page.getByRole("region", { name: "Observation timeline" })).toContainText("10 days from the first to the last");
  await expect(page.getByRole("button", { name: "Compare quantitatively" })).toBeDisabled();
  await expect(page.getByText("Not available yet: Difference, area statistics")).toBeVisible();
  await page.getByRole("region", { name: "Observation A" }).getByRole("button", { name: "Show sensor passport" }).click();
  await expect(page.locator(".passport-row", { hasText: "Registration" })).toContainText("Not registered");
  expect(calls.filter((c) => c.startsWith("POST /api/v1/investigations"))).toEqual([]);  // nothing saved
});

test("Comparison Studio with nothing chosen says so", async ({ page }) => {
  await mockApp(page, {});
  await page.goto("/explore/compare");
  await expect(page.getByRole("status")).toContainText("No observations are chosen");
});

// Screen 01 (FIXTURE-BASED): entries and the How BSO works page; unavailable items say why, nothing is invented.
test("landing: Observe/Question/Participate entries, How the observatory works, unanswered questions marked unavailable", async ({ page }) => {
  await mockApp(page, {});
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "The Earth is observed in many ways. But never completely." })).toBeVisible();
  await expect(page.getByRole("link", { name: "Explore →" }).first()).toHaveAttribute("href", "/map");
  await expect(page.getByText(/Unanswered questions: not yet available \(M14\)/)).toBeVisible();
  await page.getByRole("link", { name: "How the observatory works" }).click();
  await expect(page).toHaveURL(/\/how-it-works$/);
  await expect(page.getByText(/Not yet decided/)).toBeVisible();
});


test("up to eight acquisitions can be ticked, no more, and the Studio shows all of them", async ({ page }) => {
  const many = Array.from({ length: 9 }, (_, i) => item(`S2_${i}`, `2026-11-${String(20 - i).padStart(2, "0")}T05:00:00Z`, `k${i}`));
  await mockApp(page, { "POST /api/v1/discovery/search": discovery({ items: many, total_returned: 9, total_matched: 9, distinct_acquisitions: 9, unknown_identity: 0 }) });
  await openStudio(page);
  const boxes = page.getByRole("checkbox", { name: /^Compare / });
  for (let i = 0; i < 8; i++) await boxes.nth(i).check();
  await expect(boxes.nth(8)).toBeDisabled();  // the ninth is refused
  await expect(page.getByText("Opens the 8 ticked acquisitions side by side.")).toBeVisible();
  await page.getByRole("button", { name: "Compare observations →" }).click();
  for (const side of ["A", "B", "H"]) await expect(page.getByRole("region", { name: `Observation ${side}` })).toBeVisible();
  await expect(page.getByRole("region", { name: "Observation timeline" })).toContainText("H: ");
  await expect(page.getByText("a difference is computed from two scenes at a time")).toBeVisible();
});

test("NDVI and Radar on the Place Observatory open a 'not live' popup instead of doing nothing", async ({ page }) => {
  await mockApp(page, { "POST /api/v1/discovery/search": discovery() });
  await openStudio(page);
  await page.getByRole("button", { name: "NDVI", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "NDVI is not live here" })).toContainText("saved investigation");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.getByRole("button", { name: "Radar", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Radar is not drawn on this map" })).toContainText("Sentinel-1 scenes are listed");
});

test("Landsat scenes are listed apart from the Sentinel-2 list, with NDVI only after registration", async ({ page }) => {
  const scene = { ...item("LC09_L2SP_144051_20261205_02_T1", "2026-12-05T05:11:04Z", null, null), collection_id: "landsat_c2_l2",
    platform: { name: "platform", value: "landsat-9", status: "REPORTED", source: "provider" } };
  await mockApp(page, { "POST /api/v1/discovery/search": discovery(),
    LANDSAT: discovery({ collection: "landsat_c2_l2", items: [scene], total_returned: 1, total_matched: 1, distinct_acquisitions: 1 }) });
  await openStudio(page);
  await expect(page.getByTestId("landsat-source")).toContainText("1 scene");
  const section = page.getByRole("region", { name: "Landsat scenes" });
  await expect(section).toContainText("Landsat 9");
  await expect(section).toContainText("NDVI can be computed after the scene is registered");
  await expect(section.getByRole("checkbox")).toHaveCount(1);  // details can be compared
});

test("terrain shows elevation as static context, and a failed read says nothing about the place", async ({ page }) => {
  await mockApp(page, { "POST /api/v1/discovery/search": discovery() });
  await openStudio(page);
  await expect(page.getByTestId("terrain")).toContainText("860 to 916 m");
  await expect(page.getByTestId("terrain")).toContainText("surface model");

  await page.route("**/api/v1/terrain/summary", (r) => r.fulfill({ status: 502, json: { detail: "unavailable" } }));
  await page.reload();
  await openStudio(page);
  await expect(page.getByText("Elevation is unavailable right now. This says nothing about the place.")).toBeVisible();
});

test("a Landsat scene can be selected from the list or the timeline, and the timeline filters by source", async ({ page }) => {
  const scene = { ...item("LC09_L2SP_144051_20261205_02_T1", "2026-12-05T05:11:04Z", null, null), collection_id: "landsat_c2_l2",
    platform: { name: "platform", value: "landsat-9", status: "REPORTED", source: "provider" } };
  await mockApp(page, { "POST /api/v1/discovery/search": discovery(), "POST /api/v1/discovery/passport": CANDIDATE_PASSPORT,
    LANDSAT: discovery({ collection: "landsat_c2_l2", items: [scene], total_returned: 1, total_matched: 1, distinct_acquisitions: 1 }) });
  await openStudio(page);
  await expect(page.getByText("Weather and ground sources were not searched.")).toBeVisible();

  const inList = page.getByRole("region", { name: "Landsat scenes" }).getByRole("button");
  await inList.click();
  await expect(inList).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("region", { name: "Selected observation" })).toContainText("Landsat 9");
  await expect(page.getByText(/Read live from the provider for Landsat 9/)).toBeVisible();

  const l9 = page.getByRole("listitem").getByRole("button", { name: "Landsat 9, 05 Dec 2026" });
  await expect(l9).toHaveAttribute("aria-pressed", "true");  // the timeline shows the same selection

  await page.getByRole("button", { name: "Satellites" }).click();
  await page.getByText("Sentinel-2 L2A (", { exact: false }).click();  // the label text, not only the box
  await expect(page.getByRole("checkbox", { name: /Sentinel-2 L2A/ })).not.toBeChecked();
  await expect(page.getByRole("listitem").getByRole("button", { name: /^Sentinel-2/ })).toHaveCount(0);
  await expect(l9).toBeVisible();
  await page.getByRole("button", { name: "All sources" }).click();
  await expect(page.getByRole("listitem").getByRole("button", { name: /^Sentinel-2/ }).first()).toBeVisible();

  for (const [menu, source] of [["Ground", "Ground sensors"], ["Models", "Weather reanalysis"]]) {
    await page.getByRole("button", { name: menu }).click();
    await expect(page.getByRole("group", { name: `${menu} sources` })).toContainText(`${source}`);
    await expect(page.getByRole("group", { name: `${menu} sources` }).getByRole("checkbox").first()).toBeDisabled();
  }

  // A Landsat scene and a Sentinel-2 scene can be compared together, with the limits stated.
  await page.getByRole("checkbox", { name: "Compare Landsat 9, 05 Dec 2026" }).check();
  await page.getByRole("checkbox", { name: "Compare Sentinel-2A, 23 Nov 2026" }).check();
  // Landsat has no picture (service failure), Sentinel-2 does: one failure does not hide the other.
  await page.route("**/api/v1/scene-views", (r) => r.request().postDataJSON().sensor === "landsat" ? r.fulfill({ status: 502, json: { detail: "unavailable" } }) : r.fallback());
  await page.getByRole("button", { name: "Compare observations →" }).click();
  await expect(page.getByRole("region", { name: "Observation A" })).toContainText("Landsat 9");
  await expect(page.getByRole("region", { name: "Observation B" })).toContainText("Sentinel-2A");
  await expect(page.getByRole("note")).toContainText("different instruments");
  await expect(page.getByRole("region", { name: "Observation A" })).toContainText("No picture of your area");
  await expect(page.getByRole("img", { name: "Observation B: the selected area in true colour" })).toBeVisible();
});

test("radar scenes are searched, selectable and comparable, with no cloud figure and radar wording", async ({ page }) => {
  const scene = { ...item("S1D_IW_GRDH_1SDV_20261208T003701_20261208T003726_005806_00B2E5", "2026-12-08T00:37:13Z", null, null), collection_id: "sentinel_1_grd",
    platform: { name: "platform", value: "sentinel-1d", status: "REPORTED", source: "provider" } };
  await mockApp(page, { "POST /api/v1/discovery/search": discovery(), "POST /api/v1/discovery/passport": CANDIDATE_PASSPORT,
    RADAR: discovery({ collection: "sentinel_1_grd", items: [scene], total_returned: 1, total_matched: 1, distinct_acquisitions: 1 }) });
  await openStudio(page);
  await expect(page.getByTestId("radar-source")).toContainText("1 scene");
  const list = page.getByRole("region", { name: "Radar scenes" });
  await list.getByRole("button").click();
  await expect(page.getByRole("region", { name: "Selected observation" })).toContainText("does not apply (radar sees through cloud)");
  await expect(page.getByRole("listitem").getByRole("button", { name: "Sentinel-1D, 08 Dec 2026" })).toHaveAttribute("aria-pressed", "true");

  await list.getByRole("checkbox").check();
  await page.getByRole("checkbox", { name: "Compare Sentinel-2A, 23 Nov 2026" }).check();
  await page.getByRole("button", { name: "Compare observations →" }).click();
  await expect(page.getByRole("img", { name: "Observation A: the selected area in radar" })).toBeVisible();
  await expect(page.getByRole("note")).toContainText("not colour");
});

const COVERAGE = {
  policy: { id: "scene-set-coverage/1", validation: "NOT_VALIDATED" }, area_m2: 1_000_000, cell_m: 10,
  class_share: { clear: 0.7, radar_only: 0, obscured: 0.3, not_assessed: 0, not_observed: 0 },
  clear_looks_share: { "0": 0.3, "1": 0.5, "2+": 0.2 }, records: ["r1", "r2"], not_read: [],
  findings: [
    { kind: "insight", title: "What optical scenes saw", text: "At least one optical scene saw 70% of your area clearly.", rule: "Share with a clear look.", numbers: { clear_share: 0.7 }, records: ["x"], action: null, epistemic_class: "INFERRED" },
    { kind: "blind_spot", title: "Hidden from every optical scene", text: "30% of your area has no clear optical view on any chosen date.", rule: "No clear look.", numbers: { share: 0.3 }, records: ["x"], action: null, epistemic_class: "INFERRED" },
    { kind: "next", title: "Find a clearer date", text: "Check older optical scenes.", rule: "Below 80%.", numbers: {}, records: [], action: "find_clearer", epistemic_class: null },
  ],
  pairs: [{ a: 0, b: 1, a_label: "Sentinel-2 13 Nov 2026", b_label: "Sentinel-2 23 Nov 2026", can_subtract: true, reasons: [], common_clear_share: 0.5 }],
  unanswered: [{ property: "water_quality", label: "Chemical state of water", could: ["Field water sampling"] }],
  passes: [{ sensor: "sentinel2", date: "2026-11-13", satellite: "S2A", item_ids: ["x"], clear_share: 0.6, obscured_share: 0.4, outside_share: 0 },
    { sensor: "sentinel2", date: "2026-11-23", satellite: "S2A", item_ids: ["y"], clear_share: 0.7, obscured_share: 0.3, outside_share: 0 }],
  image_corners: [[77, 13], [77.1, 13], [77.1, 12.9], [77, 12.9]],
  images: { coverage: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", clear_looks: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==" },
};

test("Blind Spot Explorer computes what the ticked scenes missed, for a guest, without saving anything", async ({ page }) => {
  const calls = apiCalls(page);
  await mockApp(page, { "POST /api/v1/discovery/search": discovery(), "POST /api/v1/coverage": COVERAGE });
  await openStudio(page);
  const boxes = page.getByRole("checkbox", { name: /^Compare / });
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  const asked = page.waitForRequest((r) => new URL(r.url()).pathname === "/api/v1/coverage");
  await page.getByRole("link", { name: "Explore blind spots →" }).click();
  expect((await asked).postDataJSON().scenes).toHaveLength(2);
  await expect(page.getByRole("region", { name: "Coverage at a glance" })).toContainText("not a confidence score");
  await expect(page.getByRole("region", { name: "Why are there blind spots here?" })).toContainText("longest gap is 10 days");
  await page.getByRole("button", { name: "Observation gaps", exact: true }).click();
  await expect(page.getByRole("table")).toContainText("Cloud over whole scene");
  expect(calls.filter((c) => c.startsWith("POST /api/v1/investigations"))).toEqual([]);
});

test("saving from the Comparison Studio opens the saved studio; one press registers and starts NDVI per scene", async ({ page }) => {
  const calls = apiCalls(page);
  const inv = { investigation_id: INV_ID };
  await mockApp(page, {
    "GET /api/v1/auth/session": SIGNED_IN, "POST /api/v1/discovery/search": discovery(),
    "POST /api/v1/investigations": { ...inv, created_at: "2026-12-09T00:00:00Z" },
    [`POST /api/v1/investigations/${INV_ID}/aoi`]: { aoi_id: "a1", version_number: 1 },
  });
  await openStudio(page);
  const boxes = page.getByRole("checkbox", { name: /^Compare / });
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await page.getByRole("button", { name: "Compare observations →" }).click();
  const aoi = page.waitForRequest((r) => new URL(r.url()).pathname === `/api/v1/investigations/${INV_ID}/aoi`);
  // The saved investigation answers with the very area that was posted.
  await page.route(`**/api/v1/investigations/${INV_ID}`, async (r) => {
    const geometry = (await aoi).postDataJSON().geojson;
    await r.fulfill({ json: { id: INV_ID, title: "Saved", slug: "s", status: "ACTIVE", created_at: "2026-12-09T00:00:00Z", updated_at: "2026-12-09T00:00:00Z",
      questions: [], aoi: { id: "a1", geometry_geojson: JSON.stringify({ type: "MultiPolygon", coordinates: [geometry.coordinates] }) } } });
  });
  await page.getByRole("button", { name: "Save this area as an investigation" }).click();
  await expect(page).toHaveURL(new RegExp(`/investigations/${INV_ID}/compare$`));
  await expect(page.getByRole("button", { name: "Register and compute NDVI" })).toBeEnabled();
  expect(calls.filter((c) => c.includes("/processing"))).not.toContain("POST /api/v1/processing-experiments");  // nothing until pressed
});

test("Blind Spot Explorer on a saved area with nothing ticked finds the newest scenes itself", async ({ page }) => {
  const square = { type: "MultiPolygon", coordinates: [[[[77, 12.9], [77.1, 12.9], [77.1, 13], [77, 13], [77, 12.9]]]] };
  await mockApp(page, { "POST /api/v1/discovery/search": discovery(), "POST /api/v1/coverage": COVERAGE,
    [`GET /api/v1/investigations/${INV_ID}`]: { id: INV_ID, title: "Saved", slug: "s", status: "ACTIVE", created_at: "2026-12-09T00:00:00Z",
      updated_at: "2026-12-09T00:00:00Z", questions: [], aoi: { id: "a1", geometry_geojson: JSON.stringify(square) } },
    [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [] });
  const asked = page.waitForRequest((r) => new URL(r.url()).pathname === "/api/v1/coverage");
  await page.goto(`/investigations/${INV_ID}/blind-spots`);
  expect((await asked).postDataJSON().scenes.length).toBeGreaterThan(0);
  await expect(page.getByText("No scenes ticked, so this uses the newest")).toBeVisible();
  await expect(page.getByRole("region", { name: "Coverage at a glance" })).toContainText("not a confidence score");
});

test("the analysis reaches the Studio and Many Ways of Knowing, with how it was worked out and a search for a clearer date", async ({ page }) => {
  await mockApp(page, { "POST /api/v1/discovery/search": discovery(), "POST /api/v1/coverage": COVERAGE,
    "GET /api/v1/ways-of-knowing": { properties: { water_quality: "Chemical state of water" }, all_methods: [], recommendations: [], signals: [], grounding: "general",
      signal_policy: { id: "p", status: "NOT_VALIDATED", note: "" }, suggested_properties: [], unresolved: [], existing_evidence: [], potentially_relevant_datasets: [], complementary_methods_not_connected: [],
      needs_fieldwork: [], collaboration_opportunities: [], registry: { version: "t", validation_status: "NOT_VALIDATED", validation_note: "" }, inputs: { evidence_count: 0, spatial_missingness_assessments: 0, used: [], not_used: [] } } });
  await openStudio(page);
  await expect(page.getByText("30% of your area has no clear optical view")).toBeVisible();  // place page
  const boxes = page.getByRole("checkbox", { name: /^Compare / });
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await page.getByRole("button", { name: "Compare observations →" }).click();
  const side = page.getByRole("complementary", { name: "Analysis" });
  await expect(side.getByRole("region", { name: "Key insights" })).toContainText("saw 70% of your area");
  await expect(side.getByRole("region", { name: "Possible blind spots" })).toContainText("30% of your area");
  await side.getByText("How this was worked out").first().click();
  await expect(side).toContainText("Class: inferred from the quality masks. Records: x.");
  await expect(page.getByRole("table", { name: "Which pairs can be compared" })).toContainText("Allowed: same method and grid");
  await expect(page.getByRole("group", { name: "Compare mode" })).toBeVisible();
  await side.getByRole("button", { name: "Find a clearer date" }).click();
  await expect(side.getByRole("status")).toContainText(/Best found|None of|No older scenes/);
  await side.getByRole("link", { name: "What else could answer your question →" }).click();
  await expect(page.getByRole("region", { name: "What remains unanswered?" })).toContainText("Field water sampling");
});

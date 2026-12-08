// M05 (D-M05-1): the NDVI form is reachable (it was mounted nowhere) and sends what the operation
// takes: one source observation version, sentinel2_ndvi 2.0.0, the investigation's area.
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

const EV = "00000000-0000-4000-8000-0000000000e1", VER = "00000000-0000-4000-8000-0000000000e2";
const AOI = { id: "00000000-0000-4000-8000-0000000000a1", version_number: 1, name: "Area",
  geometry_geojson: { type: "Polygon", coordinates: [[[77.65, 12.92], [77.68, 12.92], [77.68, 12.94], [77.65, 12.92]]] } };

test("Map tab: Compute NDVI submits one scene to sentinel2_ndvi 2.0.0 over the area", async ({ page }) => {
  await mockApp(page, {
    ...popupApi("x"),
    [`GET /api/v1/investigations/${INV_ID}`]: { ...investigation, aoi: AOI },
    [`GET /api/v1/investigations/${INV_ID}/evidence`]: [
      { id: EV, title: "earth_search / S2C_T43PGQ", evidence_kind: "SOURCE_OBSERVATION", epistemic_class: "EMPIRICAL", version_count: 1 },
      { id: "00000000-0000-4000-8000-0000000000e3", title: "sentinel2_ndvi v2.0.0 output", evidence_kind: "DERIVED_PRODUCT", epistemic_class: "EMPIRICAL", version_count: 1 }],
    [`GET /api/v1/evidence/${EV}/versions`]: [{ id: VER, version_number: 1, integrity_state: "VERIFIED", created_at: "2026-12-09T00:00:00Z" }],
    [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [],
  });
  const sent: unknown[] = [];
  await page.route("**/api/v1/processing-experiments", async (route) => {
    sent.push(route.request().postDataJSON());
    await route.fulfill({ status: 422, json: { detail: "stopped by the test" } });
  });
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: /^Map/ }).click();
  await page.getByRole("button", { name: "+ Compute NDVI" }).click();
  await page.getByLabel("Job name").fill("NDVI check");
  const scene = page.getByLabel("Scene (source observation)");
  await expect(scene.locator("option")).toHaveText(["— select evidence —", "earth_search / S2C_T43PGQ"]);  // products are not scenes
  await scene.selectOption(EV);
  await page.getByLabel("Version").selectOption(VER);
  await page.getByRole("button", { name: "Submit job" }).click();
  await expect.poll(() => sent.length).toBe(1);
  expect(sent[0]).toMatchObject({ operation_name: "sentinel2_ndvi", operation_version: "2.0.0", aoi_version_id: AOI.id,
    parameters: { cloud_mask_policy: "strict" }, inputs: [{ evidence_version_id: VER, input_order: 0 }] });
  expect((sent[0] as { inputs: unknown[] }).inputs).toHaveLength(1);
});

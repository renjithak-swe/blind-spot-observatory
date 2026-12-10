// M05 (D-M05-1): the NDVI form is reachable (it was mounted nowhere) and sends what the operation
// takes: one source observation version, sentinel2_ndvi 2.0.0, the investigation's area.
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

const EV = "00000000-0000-4000-8000-0000000000e1", VER = "00000000-0000-4000-8000-0000000000e2";
const AOI = { id: "00000000-0000-4000-8000-0000000000a1", version_number: 1, name: "Area",
  geometry_geojson: { type: "Polygon", coordinates: [[[77.65, 12.92], [77.68, 12.92], [77.68, 12.94], [77.65, 12.92]]] } };

for (const [platform, operation, version] of [["sentinel-2c", "sentinel2_ndvi", "2.0.0"], ["landsat-9", "landsat_ndvi", "1.0.0"], ["sentinel-1d", "", ""]]) test(`Map tab: Compute NDVI on a ${platform} scene submits ${operation} ${version} over the area`, async ({ page }) => {
  await mockApp(page, {
    ...popupApi("x"),
    [`GET /api/v1/evidence-versions/${VER}/sensor-passport`]: { acquisition: { platform: { value: platform, status: "REPORTED", source: "provider" } } },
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
  if (!operation) {  // radar: refused before submitting, with the reason
    await expect(page.getByRole("status").filter({ hasText: "radar scene" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Submit job" })).toBeDisabled();
    return;
  }
  await page.getByRole("button", { name: "Submit job" }).click();
  await expect.poll(() => sent.length).toBe(1);
  expect(sent[0]).toMatchObject({ operation_name: operation, operation_version: version, aoi_version_id: AOI.id,
    parameters: { cloud_mask_policy: "strict" }, inputs: [{ evidence_version_id: VER, input_order: 0 }] });
  expect((sent[0] as { inputs: unknown[] }).inputs).toHaveLength(1);
});

// M05-S5: two NDVI results → the server's compatibility verdict → difference only when allowed.
const job = (n: number, op = "sentinel2_ndvi") => ({
  job_id: `00000000-0000-4000-8000-00000000000${n}`, status: "SUCCEEDED", created_at: "2026-12-09T00:00:00Z",
  started_at: null, finished_at: "2026-12-09T00:01:00Z", error_code: null,
  experiment_id: `00000000-0000-4000-8000-0000000000f${n}`, experiment_name: `NDVI ${n}`, operation_name: op,
  operation_version: op === "sentinel2_ndvi" ? "2.0.0" : "1.0.0", aoi_version_id: AOI.id,
  product_version_id: `00000000-0000-4000-8000-0000000000d${n}` });

for (const [allowed, reasons] of [[true, []], [false, ["computed on different grids"]]] as const) {
  test(`Compare two NDVI results: difference ${allowed ? "offered" : "refused with the server's reasons"}`, async ({ page }) => {
    await mockApp(page, {
      ...popupApi("x"),
      [`GET /api/v1/investigations/${INV_ID}`]: { ...investigation, aoi: AOI },
      [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [job(1), job(2), job(3, "source_preview")],
      [`GET /api/v1/evidence-versions/${job(1).product_version_id}/compatibility/${job(2).product_version_id}`]: {
        quantitative: { allowed, reasons }, visual: { allowed: true, how: "side by side" } },
    });
    const sent: unknown[] = [];
    await page.route("**/api/v1/processing-experiments", async (route) => {
      sent.push(route.request().postDataJSON());
      await route.fulfill({ status: 422, json: { detail: "stopped by the test" } });
    });
    await page.goto(`/investigations/${INV_ID}`);
    await page.getByRole("button", { name: /^Map/ }).click();
    await page.getByRole("button", { name: "+ Compare two NDVI results" }).click();
    await expect(page.getByLabel("First result").locator("option")).toHaveCount(3);  // a preview is not an NDVI result
    await page.getByLabel("First result").selectOption(job(1).job_id);
    await page.getByLabel("Second result").selectOption(job(2).job_id);
    const submit = page.getByRole("button", { name: "Compute difference" });
    if (!allowed) {
      await expect(page.getByRole("status")).toContainText("computed on different grids");
      await expect(submit).toBeDisabled();
      return;
    }
    await expect(page.getByRole("status")).toContainText("Numeric difference allowed");
    await submit.click();
    await expect.poll(() => sent.length).toBe(1);
    expect(sent[0]).toMatchObject({ operation_name: "ndvi_difference", operation_version: "1.0.0", aoi_version_id: AOI.id,
      inputs: [{ evidence_version_id: job(1).product_version_id }, { evidence_version_id: job(2).product_version_id }] });
  });
}

// Invariant 1 in the UI: a masked pixel reads "no valid value … not 0", never a number.
test("Pixel inspection: a masked pixel is shown as no valid value, not 0", async ({ page }) => {
  await mockApp(page, {
    ...popupApi("x"),
    [`GET /api/v1/investigations/${INV_ID}`]: { ...investigation, aoi: AOI },
    [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [job(1)],
    [`GET /api/v1/processing-experiments/${job(1).experiment_id}/manifest`]: { manifest_id: "m", checksum: "c", published_at: "2026-12-09",
      manifest: { operation: { name: "sentinel2_ndvi", version: "2.0.0" }, inputs: [], produced_at: "2026-12-09",
                  output: { s3_uri: "s3://bso-products/x", sha256: "ab", crs: "EPSG:32643", shape: [1, 1] } } },
  });
  await page.route("**/tiles/**", (route) => route.fulfill({ status: 204 }));
  await page.route("**/point/**", (route) => route.fulfill({ json: { lon: 77.66, lat: 12.93, inside_raster: true, value: null } }));
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: /^Map/ }).click();
  await page.getByLabel(/^NDVI · NDVI 1/).check();
  await expect(page.getByText("Click the map to read")).toBeVisible();
  const map = page.locator(".map-container").first();
  await map.scrollIntoViewIfNeeded();
  const box = (await map.boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);  // over the fixture's annotation, too
  await expect(page.locator("table").filter({ hasText: "Values at" })).toContainText("no valid value: excluded by the mask or outside the area, not 0");
});

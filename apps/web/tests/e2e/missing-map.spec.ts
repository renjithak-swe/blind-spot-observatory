// M06: the Missing Map has a text equivalent (T24): every class with its area, share and meaning,
// and a total that closes on the area's polygon. Contributed limitations are a separate section.
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

const AOI = { id: "00000000-0000-4000-8000-0000000000a1", version_number: 1, name: "Area",
  geometry_geojson: JSON.stringify({ type: "Polygon", coordinates: [[[77.65, 12.92], [77.68, 12.92], [77.68, 12.94], [77.65, 12.92]]] }) };
const EXP = "00000000-0000-4000-8000-0000000000f9";
const areas = { outside_footprint: 0, nodata: 0, obscured: 120_000, invalid_for_method: 49_100, unknown: 0, valid: 5_840_900 };
const total = Object.values(areas).reduce((a, b) => a + b, 0);

test("Missing map: classes, areas and meaning as a table; total closes on the polygon", async ({ page }) => {
  await mockApp(page, {
    ...popupApi("x"),
    [`GET /api/v1/investigations/${INV_ID}`]: { ...investigation, aoi: AOI },
    [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [{
      job_id: "00000000-0000-4000-8000-000000000009", status: "SUCCEEDED", created_at: "2026-12-09T00:00:00Z", started_at: null,
      finished_at: "2026-12-09T00:01:00Z", error_code: null, experiment_id: EXP, experiment_name: "Missing map: 23 Nov",
      operation_name: "missingness", operation_version: "1.0.0", aoi_version_id: AOI.id, product_version_id: null }],
    [`GET /api/v1/processing-experiments/${EXP}/manifest`]: { manifest_id: "m", checksum: "c", published_at: "2026-12-09",
      manifest: { operation: { name: "missingness", version: "1.0.0" }, inputs: [], produced_at: "2026-12-09",
        output: { s3_uri: "s3://bso-products/x", sha256: "ab", crs: "EPSG:32643", shape: [1, 1] },
        method: {
          policy: { id: "s2-l2a-missingness/1", validation: "NOT_VALIDATED", precedence: ["outside_footprint", "nodata"],
                    definitions: { valid: "usable for the NDVI method under this policy", obscured: "cloud" },
                    closure_tolerance: 0.005, limits: "It does not detect every blind spot.", area_weights: "fractional" },
          scope: { evidence_version_id: "v", acquired_at: "2026-11-23", footprint: "recorded" },
          assessment: { aoi_area_m2: total, class_area_m2: areas,
                        class_share: Object.fromEntries(Object.entries(areas).map(([k, v]) => [k, v / total])),
                        denominator: "AOI polygon area", closure: { sum_m2: total, relative_error: 0.0001, tolerance: 0.005 },
                        display_rule: "x" } } } },
  });
  await page.route("**/tiles/**", (route) => route.fulfill({ status: 204 }));
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: /^Blind Spots/ }).click();
  const table = page.getByRole("table", { name: /Where the area can and cannot be used/ });
  await expect(table.getByRole("row")).toHaveCount(1 + 6 + 1);  // header, six classes, total
  await expect(table.getByRole("row", { name: /Usable for the method/ })).toContainText("584.09 ha");
  await expect(table.getByRole("row", { name: /Usable for the method/ })).toContainText("97.2 %");
  await expect(table.getByRole("row", { name: /Not observed/ })).toContainText("0.00 ha");
  await expect(table.getByRole("row", { name: /Total/ })).toContainText("within 0.0 %");
  await expect(page.getByText("not validated by a scientific reviewer")).toBeVisible();
  await expect(page.getByText(/It does not detect every blind spot/)).toBeVisible();
  await page.getByRole("button", { name: "Uncertainty" }).click();
  await expect(page.getByRole("heading", { name: "Contributed limitations" })).toBeVisible();
});

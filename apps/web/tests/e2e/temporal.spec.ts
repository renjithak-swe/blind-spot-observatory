// M06-S2: temporal availability reads the server's categories as given. A complete search shows gaps
// as "expected under the nominal cadence, not confirmed"; a truncated one makes no gap claim (T02).
import { expect, test, type Page } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

const AOI = { id: "00000000-0000-4000-8000-0000000000a1", version_number: 1, name: "Area",
  geometry_geojson: JSON.stringify({ type: "Polygon", coordinates: [[[77.65, 12.92], [77.68, 12.92], [77.68, 12.94], [77.65, 12.92]]] }) };
const URL_ = `POST /api/v1/investigations/${INV_ID}/temporal-availability`;
const policy = { id: "s2-l2a-temporal/1", status: "NOT_VALIDATED", nominal_revisit_days: 5, gap_tolerance_days: 0.5, revisit_source: "ESA",
  unusable_valid_share_below: 0.01, limits: ["Only one provider's catalogue was searched."] };
const record = { trace_id: "t", retrieved_at: "2026-12-09T10:00:00Z", provider: "earth_search", provider_endpoint: "https://e",
  collection: "sentinel-2-c1-l2a", aoi_version_id: AOI.id, max_items: 100, registered_scenes_considered: 2, assessments_considered: 2 };
const acq = (at: string, usability: string, valid_share: number | null) =>
  ({ acquisition_key: `k${at}`, acquired_at: `${at}T05:20:00+00:00`, returned_by_search: true, registered_versions: valid_share == null ? [] : ["v"], valid_share, usability });
const base = {
  policy, record, window: { start: "2026-11-01T00:00:00+00:00", end: "2026-11-30T23:59:59+00:00" },
  counts: { acquisitions: 3, unknown_identity: 0, usable: 1, unusable: 1, not_assessed: 1 },
  acquisitions: [acq("2026-11-03", "usable", 0.96), acq("2026-11-08", "unusable", 0.002), acq("2026-11-23", "not_assessed", null)],
  question_periods: [{ label: "after the flood", start: "2026-11-25T00:00:00+00:00", end: "2026-11-30T23:59:59+00:00",
    counts: { acquisitions: 0, unknown_identity: 0, usable: 0, unusable: 0, not_assessed: 0 }, status: "not_observed" }],
};

async function open(page: Page, answer: unknown) {
  await mockApp(page, { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: { ...investigation, aoi: AOI },
    [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [],
    "GET /api/v1/discovery/providers": [{ id: "earth_search", collections: ["sentinel2_l2a_collection1"] }],
    [URL_]: answer });
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: /^Blind Spots/ }).click();
  await page.getByRole("button", { name: "Observation gaps" }).click();
  await page.getByRole("button", { name: "Assess availability" }).click();
}

test("complete search: gaps labelled not confirmed, usability per scene, period not observed", async ({ page }) => {
  await open(page, { ...base, search: { outcome: "complete", complete: true, failure: null },
    missing_opportunities: { status: "assessed", reason: null, nominal_revisit_days: 5, gaps: [
      { start: "2026-11-08T05:20:00+00:00", end: "2026-11-23T05:20:00+00:00", days: 15, label: "longer than the nominal 5-day revisit: expected under the nominal cadence, not confirmed" }] } });
  const result = page.getByTestId("temporal-result");
  await expect(result).toContainText("Complete: every matching item was read");
  await expect(result.getByRole("row", { name: /2026-11-08 2026-11-23 15/ })).toContainText("not confirmed");
  await expect(result.getByRole("row", { name: /2026-11-08 05:20/ })).toContainText("Unusable");
  await expect(result.getByRole("row", { name: /2026-11-23 05:20/ })).toContainText("Usability not assessed");
  await expect(result.getByRole("row", { name: /after the flood/ })).toContainText("not confirmed absent");
  await expect(result.getByRole("img", { name: /Timeline/ })).toBeVisible();
});

test("truncated search: no gap claim, periods unknown", async ({ page }) => {
  await open(page, { ...base, search: { outcome: "truncated", complete: false, failure: null },
    question_periods: [{ ...base.question_periods[0], status: "unknown" }],
    missing_opportunities: { status: "not_assessed", reason: "search incomplete: results were capped, so a gap could be a page not read. Narrow the window.", gaps: [] } });
  const result = page.getByTestId("temporal-result");
  await expect(result).toContainText("Incomplete: results were capped");
  await expect(result).toContainText("Not assessed: search incomplete");
  await expect(result.getByRole("row", { name: /after the flood/ })).toContainText("Unknown");
});

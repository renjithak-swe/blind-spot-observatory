// M04 (D-M04-5): the passport UI renders what the API builds. The fixture is asserted equal to
// build_passport's output by apps/api/tests/test_m04_discovery.py, so drift fails one side.
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { INV_ID, mockApp, popupApi } from "./fixtures";

const PASSPORT = JSON.parse(readFileSync(new URL("../../../api/tests/fixtures/passport_contract.json", import.meta.url), "utf8"));
const EV = PASSPORT.evidenceId as string, VER = PASSPORT.evidenceVersionId as string;

test("sensor passport shows the API's fields, with unknowns labelled", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await mockApp(page, {
    ...popupApi("x"),
    [`GET /api/v1/investigations/${INV_ID}/evidence`]: [{ id: EV, title: "earth_search / S2C_T43PGQ_20261123T052047_L2A",
      evidence_kind: "SOURCE_OBSERVATION", epistemic_class: "EMPIRICAL", version_count: 1 }],
    [`GET /api/v1/evidence/${EV}/versions`]: [{ id: VER, version_number: 1, integrity_state: "VERIFIED", created_at: "2026-12-09T00:00:00Z" }],
    [`GET /api/v1/evidence-versions/${VER}/sensor-passport`]: PASSPORT,
  });
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: /^Observations/ }).click();
  await page.getByRole("button", { name: "Inspect" }).click();
  await page.getByRole("button", { name: "Sensor passport" }).click();
  const row = (label: string) => page.locator(".passport-row", { hasText: label });
  await expect(row("Processing baseline")).toContainText("05.13");
  await expect(row("Licence terms")).toContainText("Sentinel_Data_Legal_Notice");
  await expect(row("Acquisition identity")).toContainText("derived by BSO");
  await expect(row("red (red)")).toContainText("scale 0.0001 · offset -0.1 · nodata 0 · uint16");
  await expect(row("scl")).toContainText("scale unknown · offset unknown");
  await expect(page.getByText("undefined")).toHaveCount(0);
  expect(errors).toEqual([]);
});

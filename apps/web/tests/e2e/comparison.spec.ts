import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";


// FIXTURE-BASED: the saved-investigation studio hosts the analytical panels itself (G18); the old tab redirects here.
test("saved Comparison Studio: analytics are in the screen, not behind another tab; no auto-registration", async ({ page }) => {
  const calls: string[] = [];
  page.on("request", (r) => { if (r.method() !== "GET") calls.push(`${r.method()} ${new URL(r.url()).pathname}`); });
  await mockApp(page, { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation, [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [] });
  await page.goto(`/investigations/${INV_ID}?tab=compare`);
  await expect(page).toHaveURL(new RegExp(`/investigations/${INV_ID}/compare$`));
  await expect(page.getByRole("heading", { name: "Comparison Studio" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Overlay and compare" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Area comparison and difference" })).toBeVisible();
  expect(calls).toEqual([]);
});

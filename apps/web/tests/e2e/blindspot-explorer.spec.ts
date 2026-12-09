// Screen 04 Blind Spot Explorer (G18): its own route, mock composition, no confidence score.
// FIXTURE-BASED (mocked API): proves structure and navigation, not design fidelity or live data.
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

test("Blind Spot Explorer route: views, why / missing / glance / observe-better, exits", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation, [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [] });
  await page.goto(`/investigations/${INV_ID}/blind-spots`);
  await expect(page.getByRole("heading", { name: "Blind Spot Explorer" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Why are there blind spots here?" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "What might be missing?" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Coverage at a glance" })).toBeVisible();
  await expect(page.getByText(/no scene has been assessed/i)).toBeVisible();  // unavailable, not zero
  await expect(page.getByText(/confidence at a glance/i)).toHaveCount(0);
  await expect(page.getByText("(general)").first()).toBeVisible();            // generic text is labelled general
  await expect(page.getByRole("heading", { name: "Missing map" })).toBeVisible();

  await page.getByRole("button", { name: "Uncertainty" }).click();
  await expect(page.getByRole("heading", { name: "Contributed limitations" })).toBeVisible();
  await page.getByRole("button", { name: "Observation gaps", exact: true }).click();
  await expect(page.getByRole("button", { name: "Assess availability" })).toBeVisible();

  await page.getByRole("region", { name: "What might be missing?" }).getByRole("link", { name: /Investigate/ }).first().click();     // a missing item opens Screen 05 on that property
  await expect(page).toHaveURL(new RegExp(`/investigations/${INV_ID}/ways-of-knowing\\?property=water_quality`));
});

test("old Blind Spots tab leads to the screen, it is not the screen", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation, [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [] });
  await page.goto(`/investigations/${INV_ID}?tab=blind-spots`);
  await expect(page).toHaveURL(new RegExp(`/investigations/${INV_ID}/blind-spots$`));
});

test("guest Blind Spot Explorer creates nothing and says what needs a saved area", async ({ page }) => {
  await mockApp(page, { ...popupApi("x") });
  await page.goto("/explore/blind-spots");
  await expect(page.getByRole("heading", { name: "Blind Spot Explorer" })).toBeVisible();
  await expect(page.getByText(/computed for a saved area/i)).toBeVisible();
  await expect(page.getByRole("link", { name: "Many ways of knowing →" })).toHaveAttribute("href", "/explore/ways-of-knowing");
});

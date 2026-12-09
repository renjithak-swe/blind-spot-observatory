// Screen 04 Blind Spot Explorer (slice E): structure, honest framing, no single confidence score.
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

test("Blind Spot Explorer: three views, why / missing / observe-better panels, no confidence score", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation, [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [] });
  await page.goto(`/investigations/${INV_ID}`);
  await page.getByRole("button", { name: /^Blind Spots/ }).click();
  await expect(page.getByRole("heading", { name: "Blind Spot Explorer" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Why are there blind spots here?" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "What might be missing?" })).toBeVisible();
  await expect(page.getByText("not findings about this place")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Missing map" })).toBeVisible();  // Coverage is the default view
  await expect(page.getByText(/confidence at a glance/i)).toHaveCount(0);

  await page.getByRole("button", { name: "Uncertainty" }).click();
  await expect(page.getByRole("button", { name: "Uncertainty" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("heading", { name: "Contributed limitations" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Dataset annotations" })).toBeVisible();

  await page.getByRole("button", { name: /^Temporal gaps/ }).click();  // a "why" entry opens its view
  await expect(page.getByRole("button", { name: "Assess availability" })).toBeVisible();

  await page.getByRole("button", { name: "Propose an observation →" }).click();
  await expect(page.getByRole("button", { name: "Observe Next" })).toBeVisible();
});

// Slice G: at phone width the new screens must not scroll sideways (WCAG reflow, 320 CSS px).
import { expect, test, type Page } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

test.use({ viewport: { width: 360, height: 740 } });
const overflow = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const base = { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation,
  [`GET /api/v1/investigations/${INV_ID}/processing-jobs`]: [],
  [`GET /api/v1/investigations/${INV_ID}/questions`]: { original: [{ question_id: "q", text: "Why?", requirements: null, created_at: "2026-12-09" }], alternatives: [] } };

test("Blind Spot Explorer fits a phone", async ({ page }) => {
  await mockApp(page, base);
  await page.goto(`/investigations/${INV_ID}/blind-spots`);
  await expect(page.getByRole("heading", { name: "Blind Spot Explorer" })).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(0);
});

test("Many Ways of Knowing and Question Lab fit a phone", async ({ page }) => {
  await mockApp(page, base);
  await page.goto(`/investigations/${INV_ID}/ways-of-knowing`);
  await expect(page.getByRole("heading", { name: "Many Ways of Knowing" })).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(0);
  await page.goto(`/investigations/${INV_ID}/question-lab`);
  await expect(page.getByRole("heading", { name: "What makes you curious?" })).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(0);
});

test("Comparison Studio with nothing chosen fits a phone", async ({ page }) => {
  await mockApp(page, base);
  await page.goto("/explore/compare");
  expect(await overflow(page)).toBeLessThanOrEqual(0);
});

// Knowledge Constellation. FIXTURE-BASED (mocked API).
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

const node = (id: string, kt: string, snippet: string, over = {}) => ({ id, kind: "contribution", knowledge_type: kt, epistemic_class: "SITUATED", review_state: "NOT_REVIEWED", status: "SUBMITTED", snippet, in_discussion: false, ...over });
const graph = (edges: unknown[]) => ({ nodes: [node("a", "SITUATED_KNOWLEDGE", "Greener water on morning walks"), node("b", "SCIENTIFIC_INTERPRETATION", "Mixed pixels at the shoreline", { review_state: "REVIEWED", status: "ACCEPTED" })], edges,
  disagreements: [], note: "Relationships are explicitly contributed or reviewed, never inferred." });
const api = (g: unknown) => ({ ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation, [`GET /api/v1/investigations/${INV_ID}/constellation`]: g });

test("no stated relationship means no lines, and unreviewed is shown as unreviewed", async ({ page }) => {
  await mockApp(page, api(graph([])));
  await page.goto(`/investigations/${INV_ID}/perspectives`);
  await expect(page.getByRole("heading", { name: "How is the place changing?" })).toBeVisible();
  await expect(page.getByText("No relationships have been stated yet")).toBeVisible();
  await expect(page.getByRole("img", { name: /Knowledge constellation/ }).locator("line")).toHaveCount(0);
  await expect(page.getByRole("list").getByText("Unreviewed (visible, not yet assessed)")).toBeVisible();
  await expect(page.getByText("No disagreement has been recorded")).toBeVisible();
  await page.getByRole("tab", { name: "Spatial View" }).click();
  await expect(page.getByText(/Not yet available/)).toBeVisible();
});

test("a stated relationship draws one labelled line and filters the related list", async ({ page }) => {
  await mockApp(page, api(graph([{ id: "e", source: "b", target: "a", relation_type: "CONTEXTUALIZES", rationale: "Mixed pixels may explain the colour", explicit: true }])));
  await page.goto(`/investigations/${INV_ID}/perspectives`);
  await expect(page.getByRole("img", { name: /Knowledge constellation/ }).locator("line")).toHaveCount(1);
  await expect(page.getByRole("img", { name: /Knowledge constellation/ }).locator("text", { hasText: "Contextualizes" })).toBeVisible();
  await page.getByRole("button", { name: "Contextualizes" }).click();
  await expect(page.getByText("Related contributions (2)")).toBeVisible();
  await page.getByRole("tab", { name: "Evidence Threads" }).click();
  await expect(page.getByText(/Mixed pixels may explain the colour/)).toBeVisible();
  await expect(page.getByText("Knowledge type (what it is)")).toBeVisible();
});

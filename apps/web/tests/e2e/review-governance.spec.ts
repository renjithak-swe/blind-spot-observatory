// M09-S1 Screen 14. FIXTURE-BASED (mocked API).
import { expect, test } from "@playwright/test";
import { mockApp, popupApi } from "./fixtures";

const CID = "00000000-0000-4000-8000-0000000000d1";
const SIGNED_IN = { authenticated: true, methods: { oidc: false, dev: true }, csrf_token: "c", actor: { id: "a", display_name: "R" } };
const mine = [{ id: CID, investigation_id: "i", investigation_title: "Agara Lake", contribution_type: "OBSERVATION", epistemic_class: "SITUATED", review_state: "NOT_REVIEWED", status: "NEEDS_REVISION", snippet: "The water appears greener", created_at: "2025-04-10T00:00:00Z", latest_outcome: "NEEDS_REVISION", messages: 1 }];
const record = { id: CID, investigation_id: "i", contribution_type: "OBSERVATION", epistemic_class: "SITUATED", review_state: "NOT_REVIEWED", status: "NEEDS_REVISION", content: { account: "The water appears greener than usual" }, created_at: "2025-04-10T00:00:00Z", current_consent: { attribution_policy: "ANONYMOUS", permitted_audiences: ["STEWARDS"], permitted_purposes: ["REVIEW"], spatial_precision_policy: "NONE" } };
const reviews = [{ id: "r", reviewer_role: "Local ecologist", outcome: "NEEDS_REVISION", rationale: "Could you clarify whether this was one visit?", reviewed_at: "2025-04-11T00:00:00Z" }];
const dlg = { your_role: "CONTRIBUTOR", messages: [{ id: "m", author_role: "REVIEWER", body: "Once or several visits?", created_at: "2025-04-11T00:00:00Z", mine: false }] };

test("my contributions, record with separate status and review state, dialogue, honest appeals and governance", async ({ page }) => {
  const rec = await mockApp(page, { ...popupApi("x"), "GET /api/v1/auth/session": SIGNED_IN, "GET /api/v1/me/contributions": mine,
    [`GET /api/v1/contributions/${CID}`]: record, [`GET /api/v1/contributions/${CID}/reviews`]: reviews, [`GET /api/v1/contributions/${CID}/dialogue`]: dlg });
  await page.goto("/review");
  await expect(page.getByRole("heading", { name: "How do we care for shared knowledge?" })).toBeVisible();
  await expect(page.getByText("Clarification requested")).toBeVisible();
  await expect(page.getByText("Reviewer asks for clarification")).toBeVisible();
  await expect(page.getByText("Not reviewed")).toBeVisible();          // review state is its own fact
  await page.getByRole("link", { name: /Observation · 2025-04-10/ }).click();
  await expect(page.getByRole("heading", { name: "Original contribution" })).toBeVisible();
  await expect(page.getByText("Could you clarify whether this was one visit?")).toBeVisible();
  await expect(page.getByText("Once or several visits?")).toBeVisible();
  await expect(page.getByText("Replying does not change the review state")).toBeVisible();
  await page.getByRole("tab", { name: "Appeals" }).click();
  await expect(page.getByText("Not yet available")).toBeVisible();
  await page.getByRole("tab", { name: "Withdrawal" }).click();
  await expect(page.getByRole("button", { name: "Request withdrawal" })).toBeVisible();
  await page.getByRole("link", { name: "Observatory governance" }).click();
  await expect(page.getByText("Not yet established").first()).toBeVisible();
  expect(rec.dialogs).toEqual([]);
});

test("guest sees only a sign-in note", async ({ page }) => {
  await mockApp(page, { ...popupApi("x") });
  await page.goto("/review");
  await expect(page.getByText(/Sign in to see your contributions/)).toBeVisible();
});

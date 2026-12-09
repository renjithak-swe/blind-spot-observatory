// M08-S1 draft workspace. FIXTURE-BASED (mocked API): behaviour of the UI against the contract, not live data.
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

const CID = "00000000-0000-4000-8000-0000000000c1";
const SIGNED_IN = { authenticated: true, methods: { oidc: false, dev: true }, csrf_token: "c", actor: { id: "a", display_name: "Researcher" } };
const OPTIONS = { version: "provisional-0", status: "PROVISIONAL", note: "Provisional technical defaults.", public_publishing_enabled: false,
  purposes: { REVIEW: "Let reviewers read it to review it" }, audiences: { STEWARDS: "Stewards", PUBLIC: "Anyone (not available)" },
  attribution: { ANONYMOUS: "Shown without a name", DISPLAY_NAME: "Shown with my display name" }, spatial_precision: { NONE: "Share no location" } };
const draft = (over: Record<string, unknown> = {}) => ({ id: CID, investigation_id: INV_ID, contribution_type: "OBSERVATION", epistemic_class: "SITUATED", status: "DRAFT", revision: 1,
  content: { account: "The lake looked green." }, consent: null, ineligible_reasons: ["Choose who may see it (consent), how you are credited and what location is shared."], ...over });
const PREVIEW = { status: "DRAFT", only_you_can_see_this_now: true, consent_chosen: false, audiences: [{ audience: "STEWARDS", label: "Stewards", visible: false, reason: "Nothing is shared while this is a draft", sees: null }] };

test("draft: nothing is chosen for you, submit is blocked with reasons, a stale save is a conflict, discard asks first", async ({ page }) => {
  const rec = await mockApp(page, { ...popupApi("x"), "GET /api/v1/auth/session": SIGNED_IN, [`GET /api/v1/investigations/${INV_ID}`]: investigation,
    "GET /api/v1/consent/options": OPTIONS, [`GET /api/v1/contributions/${CID}/draft`]: draft(), [`GET /api/v1/contributions/${CID}/disclosure-preview`]: PREVIEW });
  await page.route(`**/api/v1/contributions/${CID}/draft`, (r) => r.request().method() === "PUT"
    ? r.fulfill({ status: 409, json: { detail: { error: "revision_conflict", current_revision: 2, current_content: { account: "Edited on my phone" }, message: "changed" } } })
    : r.fallback());
  await page.goto(`/investigations/${INV_ID}/drafts/${CID}`);
  await expect(page.getByText("Right now only you can see this.")).toBeVisible();
  for (const box of await page.getByRole("checkbox").all()) if (await box.isEnabled()) await expect(box).not.toBeChecked();   // deny by default
  await expect(page.getByRole("checkbox", { name: /Anyone/ })).toBeDisabled();
  await expect(page.getByRole("radio", { checked: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Submit" })).toBeDisabled();
  await expect(page.getByLabel("Before you can submit")).toContainText("Choose who may see it");

  await page.getByLabel("Your account").fill("The lake looked green today.");
  await expect(page.getByText("Unsaved changes")).toBeVisible();
  await page.getByRole("button", { name: "Save draft" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Nothing was overwritten" })).toContainText("now revision 2");
  await page.getByRole("button", { name: /Load the newer version/ }).click();
  await expect(page.getByLabel("Your account")).toHaveValue("Edited on my phone");

  await page.getByRole("button", { name: "Discard this draft…" }).click();
  await expect(page.getByRole("alertdialog", { name: "Confirm discard" })).toBeVisible();
  await page.getByRole("button", { name: "Keep it" }).click();
  expect(rec.dialogs).toEqual([]);  // no browser dialogs
});

test("guest sees no draft tools, only the reason", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation });
  await page.goto(`/investigations/${INV_ID}/drafts`);
  await expect(page.getByText(/Nothing is stored for guests/)).toBeVisible();
});

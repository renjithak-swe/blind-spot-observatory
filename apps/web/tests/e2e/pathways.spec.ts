// M10 Screens 06-10. FIXTURE-BASED (mocked API): UI behaviour against the contract.
import { expect, test } from "@playwright/test";
import { INV_ID, mockApp, popupApi } from "./fixtures";

const SIGNED_IN = { authenticated: true, methods: { oidc: false, dev: true }, csrf_token: "c", actor: { id: "a", display_name: "R" } };
const CID = "00000000-0000-4000-8000-0000000000e1";
const OPTIONS = { version: "provisional-0", status: "PROVISIONAL", note: "Provisional.", public_publishing_enabled: false, purposes: { REVIEW: "Review" }, audiences: { STEWARDS: "Stewards", PUBLIC: "Anyone" }, attribution: { ANONYMOUS: "Anonymous" }, spatial_precision: { NONE: "None" } };
const draft = (content: object) => ({ id: CID, investigation_id: INV_ID, contribution_type: "OBSERVATION", epistemic_class: "SITUATED", status: "DRAFT", revision: 1, content, consent: null, ineligible_reasons: ["Choose who may see it (consent), how you are credited and what location is shared."] });
const base = { ...popupApi("x"), "GET /api/v1/auth/session": SIGNED_IN, "GET /api/v1/investigations": [{ id: INV_ID, slug: "s", title: "Agara", status: "OPEN", created_at: "2025-01-01T00:00:00Z" }], "GET /api/v1/consent/options": OPTIONS };

test("gateway offers five starting points, each reachable", async ({ page }) => {
  const rec = await mockApp(page, { ...popupApi("x") });
  await page.goto("/perspectives");
  await expect(page.getByRole("heading", { name: "How do you see this place?" })).toBeVisible();
  const hrefs = await page.getByRole("list", { name: "Ways to contribute" }).getByRole("link").evaluateAll((a) => a.map((x) => x.getAttribute("href")));
  expect(hrefs).toEqual(["/explore/question-lab", "/perspectives/research-studio", "/perspectives/beyond-the-visible", "/perspectives/living-systems", "/perspectives/field-notebook"]);
  await expect(page.getByText("not fixed identities")).toBeVisible();
  expect(rec.external).toEqual([]);   // bundled images only
});

test("field notebook: nothing is created by opening it; save creates a private draft; unavailable parts say so", async ({ page }) => {
  const posted: string[] = [];
  await mockApp(page, base);
  await page.route("**/api/v1/contribution-drafts", (r) => { posted.push(r.request().postData() ?? ""); return r.fulfill({ status: 201, json: { contribution_id: CID, revision: 1 } }); });
  await page.route(`**/api/v1/contributions/${CID}/draft`, (r) => r.fulfill({ json: draft(Object.fromEntries(Object.entries(JSON.parse(posted[0]).content).reverse())) }));
  await page.route(`**/api/v1/contributions/${CID}/disclosure-preview`, (r) => r.fulfill({ json: { status: "DRAFT", only_you_can_see_this_now: true, consent_chosen: false, audiences: [] } }));
  await page.route(`**/api/v1/contributions/${CID}/assets`, (r) => r.fulfill({ json: [] }));
  await page.goto("/perspectives/field-notebook");
  await expect(page.getByRole("heading", { name: "The Field Notebook" })).toBeVisible();
  expect(posted).toEqual([]);
  await expect(page.getByRole("button", { name: "Save as private draft" })).toBeDisabled();
  await expect(page.getByText("Not yet available: voice notes")).toBeVisible();
  await page.getByLabel("Which investigation is this for?").selectOption(INV_ID);
  await page.getByLabel(/Tell us in your own words/).fill("The water looks greener.");
  await page.getByRole("radio", { name: "I noticed something unusual" }).check();
  await page.getByRole("button", { name: "Save as private draft" }).click();
  await expect(page).toHaveURL(new RegExp(`/perspectives/field-notebook/${CID}$`));
  const body = JSON.parse(posted[0]);
  expect(body).toMatchObject({ contribution_type: "OBSERVATION", epistemic_class: "SITUATED", content: { pathway: "field_notebook", motive: "UNUSUAL", account: "The water looks greener." } });
  await expect(page.getByRole("button", { name: "Submit" })).toBeDisabled();
  await expect(page.getByText("Right now only you can see this.")).toBeVisible();
  await expect(page.getByText("Unsaved changes")).toHaveCount(0);   // reordered keys are not an edit
});

test("living systems keeps the four observation states distinct and never calls non-detection absence", async ({ page }) => {
  await mockApp(page, base);
  await page.goto("/perspectives/living-systems");
  const states = page.getByRole("list", { name: "Observation states" });
  for (const s of ["Species observed", "Not detected", "Not surveyed", "Unknown"]) await expect(states).toContainText(s);
  await expect(states).toContainText("not the same as absent");
  await page.getByRole("button", { name: "+ Add an observation" }).click();
  const opts = await page.getByLabel("State 1").locator("option").allTextContents();
  expect(opts).toEqual(["Species observed", "Not detected", "Not surveyed", "Unknown"]);
  await expect(page.getByLabel("State 1")).toHaveValue("UNKNOWN");   // unknown is the default, never "absent"
  await expect(page.getByText(/Protect sensitive species locations/)).toBeVisible();
});

test("research studio and beyond the visible: required rights, no public or remix controls", async ({ page }) => {
  await mockApp(page, base);
  await page.goto("/perspectives/research-studio");
  await expect(page.getByRole("radio", { name: "Methodological Limitation" })).toBeChecked();
  await expect(page.getByText(/Not yet available: map drawing/)).toBeVisible();
  await page.goto("/perspectives/beyond-the-visible");
  await expect(page.getByText(/I am the creator or have the right to share this work/)).toBeVisible();
  await expect(page.getByText(/Not yet available: public display, remix or reuse/)).toBeVisible();
  await expect(page.getByText(/Not yet available: audio, video/)).toBeVisible();
});

test("guest cannot start a contribution", async ({ page }) => {
  await mockApp(page, { ...popupApi("x") });
  await page.goto("/perspectives/field-notebook");
  await expect(page.getByText(/Sign in to write a contribution/)).toBeVisible();
});

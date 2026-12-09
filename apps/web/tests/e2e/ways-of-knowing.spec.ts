// Many Ways of Knowing and Question Lab as separate screens. FIXTURE-BASED (mocked API): structure and navigation only.
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

const entry = (id: string, label: string, kind: string, availability: string, extra: Record<string, unknown> = {}) => ({
  id, kind, label, observable_properties: ["water_quality"], mechanism: `${label} mechanism`, spatial_support: "points", temporal_support: "moments",
  preconditions: ["a sampler"], limitations: ["sparse"], supported_inference: [], unsupported_inference: ["conditions elsewhere"],
  evidence_requirements: [], references: [], availability, ...extra });
const WOK = {
  registry: { version: "2026-12-09.1", digest: "d".repeat(64), validation_status: "NOT_VALIDATED", validation_note: "Not reviewed by a domain expert." },
  observable_property: "water_quality", properties: { water_quality: "Chemical, physical or microbiological state of water", water_extent: "Where open water is" },
  inputs: { evidence_count: 0, spatial_missingness_assessments: 0, used: ["observable_property"], not_used: ["question_text (free text is stored and shown, not interpreted)"] },
  grounding: "general", suggested_properties: [],
  signals: [{ id: "obscured", label: "Part of the area could not be used", state: "unknown", basis: "none", detail: "No missing-map assessment for this area." }],
  signal_policy: { id: "wok-signals/1", status: "NOT_VALIDATED", threshold_share: 0.2, note: "Provisional." }, existing_evidence: [],
  potentially_relevant_datasets: [], complementary_methods_not_connected: [entry("sar_radar", "Radar satellite imagery", "measurement", "not_connected")],
  all_methods: [entry("sar_radar", "Radar satellite imagery", "measurement", "not_connected", { pathway: "remote_sensing" }), entry("field_water_sampling", "Field measurements", "measurement", "needs_fieldwork", { pathway: "field_measurement" }), entry("situated_knowledge", "Situated and local knowledge", "situated", "participation", { pathway: "situated", limitations: [], unsupported_inference: [] })],
  needs_fieldwork: [entry("field_water_sampling", "Field measurements", "measurement", "needs_fieldwork")],
  collaboration_opportunities: [entry("situated_knowledge", "Situated and local knowledge", "situated", "participation", { limitations: [], unsupported_inference: [], preconditions: ["Consent chosen by the person"] })],
  unresolved: ["No connected data source is known to inform this property; absence of a source is not absence of the phenomenon."],
};
const SIGNED_IN = { authenticated: true, methods: { oidc: false, dev: true }, csrf_token: "c", actor: { id: "a", display_name: "Researcher" } };

const QS = { original: [{ question_id: "q1", text: "Why does the lake look different in different images?", requirements: null, created_at: "2026-12-09" }], alternatives: [] };
const base = { ...popupApi("x"), "GET /api/v1/auth/session": SIGNED_IN, [`GET /api/v1/investigations/${INV_ID}`]: investigation,
  [`GET /api/v1/investigations/${INV_ID}/questions`]: QS, [`GET /api/v1/investigations/${INV_ID}/ways-of-knowing`]: WOK, "GET /api/v1/ways-of-knowing": WOK };

test("Many Ways of Knowing: five pathway cards with honest badges; unbuilt pathways are disabled with a reason; inputs stated", async ({ page }) => {
  await mockApp(page, base);
  await page.goto(`/investigations/${INV_ID}/ways-of-knowing`);
  await expect(page.getByRole("heading", { name: "Many Ways of Knowing" })).toBeVisible();
  await expect(page.getByText("Why does the lake look different in different images?")).toBeVisible();
  for (const t of ["Remote sensing", "Field measurements", "Ecological knowledge", "Situated knowledge", "Creative inquiry"]) await expect(page.getByRole("region", { name: t })).toBeVisible();
  await expect(page.getByRole("region", { name: "Field measurements" })).toContainText("Needs fieldwork");
  await expect(page.getByRole("region", { name: "Situated knowledge" })).toContainText("Open to contribution");
  await expect(page.getByRole("region", { name: "Remote sensing" })).toContainText("Not connected");
  await expect(page.getByRole("region", { name: "Creative inquiry" })).toContainText("None known");  // never "available" by default
  await expect(page.getByRole("region", { name: "Ecological knowledge" }).getByRole("link", { name: "Explore pathway" })).toHaveAttribute("href", "/perspectives/living-systems");
  await page.getByRole("region", { name: "Situated knowledge" }).getByRole("button", { name: /Methods/ }).click();
  await expect(page.getByRole("region", { name: "Situated knowledge" })).not.toContainText("Cannot support");
  await expect(page.getByText(/Nothing about your area was assessed/)).toBeVisible();
  await expect(page.getByText(/Rules wok-signals\/1 \(NOT_VALIDATED\)/)).toBeVisible();
  await expect(page.getByText("Capability registry 2026-12-09.1 (NOT_VALIDATED)")).toBeVisible();
  await page.getByRole("link", { name: /Refine question/ }).click();
  await expect(page).toHaveURL(new RegExp(`/investigations/${INV_ID}/question-lab$`));
});

test("Many Ways of Knowing: a method addressing a computed signal shows why, labelled as from an assessment", async ({ page }) => {
  const grounded = { ...WOK, grounding: "investigation",
    signals: [{ id: "obscured", label: "Part of the area could not be used", state: "present", basis: "computed", detail: "50% of the area in the missing-map assessment." }],
    all_methods: WOK.all_methods.map((m) => m.id === "sar_radar" ? { ...m, rationale: [{ signal: "obscured", basis: "computed", text: "May help with: obscured." }] } : m) };
  await mockApp(page, { ...base, [`GET /api/v1/investigations/${INV_ID}/ways-of-knowing`]: grounded });
  await page.goto(`/investigations/${INV_ID}/ways-of-knowing`);
  await expect(page.getByText(/Grounded in assessments of your saved area/)).toBeVisible();
  await page.getByRole("region", { name: "Remote sensing" }).getByRole("button", { name: /Methods/ }).click();
  await expect(page.getByText(/Why here \(from an assessment\)/)).toBeVisible();
});

test("Many Ways of Knowing guest: question optional, public projection, nothing created", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), "GET /api/v1/ways-of-knowing": WOK });
  await page.goto("/explore/ways-of-knowing?property=water_quality");
  await expect(page.getByText(/No question yet/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Chemical, physical or microbiological state of water" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText(/No saved area: existing evidence is not consulted/)).toBeVisible();
});

test("Question Lab: its own screen, first question without an observable property, explicit save", async ({ page }) => {
  await mockApp(page, { ...base, [`GET /api/v1/investigations/${INV_ID}/questions`]: { original: [], alternatives: [] },
    [`GET /api/v1/investigations/${INV_ID}/evidence`]: [], [`POST /api/v1/investigations/${INV_ID}/questions`]: { question_id: "q2", version_number: 1 } });
  await page.goto(`/investigations/${INV_ID}/question-lab`);
  await expect(page.getByRole("heading", { name: "What makes you curious?" })).toBeVisible();
  await expect(page.getByText(/Autosaved/)).toHaveCount(0);
  await page.getByLabel("Write it in your own words").fill("Why does the lake look different?");
  await page.getByRole("button", { name: "Water quality" }).click();
  await page.getByLabel("Add your own missing evidence").fill("Inflow records");
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.getByRole("button", { name: "Invite different perspectives" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Scientist" })).toHaveAttribute("href", "/perspectives/research-studio");
  const posted = page.waitForRequest((r) => r.method() === "POST" && r.url().endsWith("/questions"));
  await page.getByRole("button", { name: "Save question →" }).click();
  const body = (await posted).postDataJSON();
  expect(body.question_text).toBe("Why does the lake look different?");
  expect(body.requirements.observable_property).toBeNull();
  expect(body.requirements.missing_evidence).toEqual(["Water quality", "Inflow records"]);
  await expect(page.getByRole("status").filter({ hasText: "Saved as version 1" })).toBeVisible();
});

test("a failed registry read is an error, not an empty answer", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation, [`GET /api/v1/investigations/${INV_ID}/questions`]: { original: [], alternatives: [] } });
  await page.goto(`/investigations/${INV_ID}/ways-of-knowing`);
  await expect(page.getByRole("alert").first()).toBeVisible();
  await expect(page.getByText(/Capability registry/)).toHaveCount(0);
});

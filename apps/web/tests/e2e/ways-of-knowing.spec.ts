// Screens 05 + 11 (slice F, M07): deterministic ways of knowing; potential is not availability;
// the person's wording is shown as written; saving details is a new version.
import { expect, test } from "@playwright/test";
import { INV_ID, investigation, mockApp, popupApi } from "./fixtures";

const entry = (id: string, label: string, kind: string, availability: string, extra: Record<string, unknown> = {}) => ({
  id, kind, label, observable_properties: ["water_quality"], mechanism: `${label} mechanism`, spatial_support: "points", temporal_support: "moments",
  preconditions: ["a sampler"], limitations: ["sparse"], supported_inference: [], unsupported_inference: ["conditions elsewhere"],
  evidence_requirements: [], references: [], availability, ...extra });
const WOK = {
  registry: { version: "2026-12-09.1", digest: "d".repeat(64), validation_status: "NOT_VALIDATED", validation_note: "Not reviewed by a domain expert." },
  observable_property: "water_quality", properties: { water_quality: "Chemical, physical or microbiological state of water", water_extent: "Where open water is" },
  inputs: { evidence_count: 0, spatial_missingness_assessments: 0 }, existing_evidence: [],
  potentially_relevant_datasets: [], complementary_methods_not_connected: [entry("sar_radar", "Radar satellite imagery", "measurement", "not_connected")],
  needs_fieldwork: [entry("field_water_sampling", "Field measurements", "measurement", "needs_fieldwork")],
  collaboration_opportunities: [entry("situated_knowledge", "Situated and local knowledge", "situated", "participation", { limitations: [], unsupported_inference: [], preconditions: ["Consent chosen by the person"] })],
  unresolved: ["No connected data source is known to inform this property; absence of a source is not absence of the phenomenon."],
};
const SIGNED_IN = { authenticated: true, methods: { oidc: false, dev: true }, csrf_token: "c", actor: { id: "a", display_name: "Researcher" } };

test("Many ways of knowing: groups say what they are; no creative or situated measurement claims; wording untouched", async ({ page }) => {
  await mockApp(page, {
    ...popupApi("x"), "GET /api/v1/auth/session": SIGNED_IN,
    [`GET /api/v1/investigations/${INV_ID}`]: investigation,
    [`GET /api/v1/investigations/${INV_ID}/questions`]: { original: [{ question_id: "q1", text: "Why does the lake look different in different images?", requirements: null, created_at: "2026-12-09" }], alternatives: [] },
    [`GET /api/v1/investigations/${INV_ID}/ways-of-knowing`]: WOK,
    [`POST /api/v1/investigations/${INV_ID}/questions`]: { question_id: "q2", version_number: 2 },
  });
  await page.goto(`/investigations/${INV_ID}?tab=interpretations`);
  await expect(page.getByRole("blockquote")).toContainText("Why does the lake look different in different images?");
  await expect(page.getByText("Methods below are possibilities, not data that exists for this place.")).toBeVisible();
  await expect(page.getByRole("region", { name: "Potentially relevant data from connected sources" })).toContainText("No connected source is known to inform this.");
  await expect(page.getByRole("region", { name: "Complementary methods, not connected" })).toContainText("nothing was searched");
  await expect(page.getByRole("region", { name: "Would need fieldwork" })).toContainText("Field measurements");
  const people = page.getByRole("region", { name: "Invite different perspectives" });
  await expect(people).toContainText("not measurements");
  await expect(people).not.toContainText("Cannot support");
  await expect(page.getByRole("region", { name: "Unsupported or unresolved" })).toContainText("absence of a source is not absence of the phenomenon");
  await expect(page.getByText("Capability registry 2026-12-09.1 (NOT_VALIDATED)")).toBeVisible();

  await page.getByText("Add optional details").click();
  await page.getByLabel("Scale").fill("whole lake");
  const posted = page.waitForRequest((r) => r.method() === "POST" && r.url().endsWith("/questions"));
  await page.getByRole("button", { name: "Save as an open question" }).click();
  const body = (await posted).postDataJSON();
  expect(body.question_text).toBe("Why does the lake look different in different images?");
  expect(body.requirements.scale).toBe("whole lake");
  await expect(page.getByRole("status").filter({ hasText: "Saved as version 2" })).toBeVisible();
});

test("a failed registry read is an error, not an empty answer", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), [`GET /api/v1/investigations/${INV_ID}`]: investigation,
    [`GET /api/v1/investigations/${INV_ID}/questions`]: { original: [], alternatives: [] } });
  await page.goto(`/investigations/${INV_ID}?tab=interpretations`);
  await expect(page.getByRole("alert").first()).toBeVisible();
  await expect(page.getByText("Methods below are possibilities")).toHaveCount(0);
});

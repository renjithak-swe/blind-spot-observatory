// M11 Screen 12 / 12A / 12B / 12C. FIXTURE-BASED (mocked API).
import { expect, test } from "@playwright/test";
import { INV_ID, mockApp, popupApi } from "./fixtures";

const SIGNED_IN = { authenticated: true, methods: { oidc: false, dev: true }, csrf_token: "c", actor: { id: "a", display_name: "R" } };
const PID = "00000000-0000-4000-8000-0000000000f1";
const rows = [
  { id: PID, investigation_id: INV_ID, investigation_title: "Agara", question: "Listening to a changing lake", status: "PROPOSED", theme: "SOUND_SENSING", created_at: "2025-01-01T00:00:00Z", collaborators: 4, discussions: 6, joined: false },
  { id: "p2", investigation_id: INV_ID, investigation_title: "Agara", question: "Water beyond its appearance", status: "ACCEPTED", theme: "WATER_QUALITY", created_at: "2025-01-02T00:00:00Z", collaborators: 0, discussions: 0, joined: false },
];
const detail = { id: PID, investigation_id: INV_ID, question: "Listening to a changing lake", status: "ACCEPTED", proposed_method: { type: "FIELD_ACOUSTIC_MONITORING", description: "Record at dawn", theme: "SOUND_SENSING" }, proposed_frequency: null, proposed_duration: null, equipment_or_source: null, validation_requirements: null, created_at: "2025-01-01T00:00:00Z" };

test("studio: choose next step, filter existing proposals, honest empty and counts", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), "GET /api/v1/proposals": rows });
  await page.goto("/proposals");
  await expect(page.getByRole("heading", { name: "What should we observe differently?" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Start a new proposal →" })).toHaveAttribute("href", "/proposals/new");
  await expect(page.getByRole("button", { name: "All proposals (2)" })).toBeVisible();
  await expect(page.getByText("4 collaborators · 6 discussions")).toBeVisible();
  await page.getByRole("button", { name: "Water (1)" }).click();
  await expect(page.getByText("Listening to a changing lake")).toHaveCount(0);
  await expect(page.getByText("Accepted for planning (no fieldwork implied)")).toBeVisible();
});

test("studio: guests see an explained empty list", async ({ page }) => {
  await mockApp(page, { ...popupApi("x"), "GET /api/v1/proposals": [] });
  await page.goto("/proposals");
  await expect(page.getByText(/guests see none/)).toBeVisible();
});

test("workspace: plan not result; join gives discussion, not edit rights", async ({ page }) => {
  const calls: string[] = [];
  await mockApp(page, { ...popupApi("x"), "GET /api/v1/auth/session": SIGNED_IN, [`GET /api/v1/proposals/${PID}`]: detail,
    [`GET /api/v1/proposals/${PID}/discussion`]: { collaborators: 0, joined: false, messages: [{ id: "m", author: "Asha", body: "Who can record at dawn?", created_at: "2025-01-03T00:00:00Z" }] } });
  await page.route(`**/api/v1/proposals/${PID}/join`, (r) => { calls.push(r.request().method()); return r.fulfill({ status: 201, json: { joined: true } }); });
  await page.goto(`/proposals/${PID}`);
  await expect(page.getByText("Accepting it does not mean any observation was made.")).toBeVisible();
  await expect(page.getByText("not specified").first()).toBeVisible();   // unknown stays unknown, not zero
  await expect(page.getByText("Who can record at dawn?")).toBeVisible();
  await expect(page.getByText(/does not let you change the proposal/)).toBeVisible();
  await page.getByRole("button", { name: "Join as a collaborator" }).click();
  await expect.poll(() => calls).toEqual(["POST"]);
});

test("design: signed-out gets a sign-in note; nothing is created", async ({ page }) => {
  await mockApp(page, { ...popupApi("x") });
  await page.goto("/proposals/new");
  await expect(page.getByText(/Sign in to write a proposal/)).toBeVisible();
});

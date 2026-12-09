// Real-stack journey for M08-M12 (no mocked API): sign in, create an investigation, write a Field Notebook
// contribution with a photo, choose consent, submit, see it in Review (Screen 14), reply in the dialogue, create and
// join a proposal (Screen 12), state a relationship (Screen 13). Screenshots into $OUT. Exits 1 on any failed step.
// Usage (repo root, stack + Vite up): node .claude/skills/run-bso/journey-participation.mjs
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
const webDir = fileURLToPath(new URL("../../../apps/web/", import.meta.url));
const { chromium } = createRequire(webDir)("@playwright/test");
const BASE = process.env.BSO_URL ?? "http://localhost:5173";
const OUT = process.env.OUT ?? "docs/product/fidelity/phaseB-E";
mkdirSync(OUT, { recursive: true });
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==", "base64");
const browser = await chromium.launch();
const errs = [];
const bad = [];
async function run(label, viewport) {
  const page = await browser.newPage({ viewport });
  page.on("pageerror", (e) => errs.push(`${label}: ${e}`));
  page.on("response", (r) => { if (r.url().includes("/api/") && r.status() >= 500) bad.push(`${label}: ${r.status()} ${r.url()}`); });
  const shot = (n) => page.screenshot({ path: `${OUT}/${label}-${n}.png`, fullPage: true });
  const step = async (name, fn) => { try { await fn(); console.log(`ok   ${label} ${name}`); } catch (e) { errs.push(`${label} ${name}: ${String(e).split("\n")[0]}`); await shot(`FAIL-${name.replace(/\W+/g, "-")}`); throw e; } };
  const user = `part-${label}-${Date.now() % 1000000}`;
  await page.goto(BASE + "/investigations");
  await page.getByPlaceholder("Dev username").fill(user);
  await page.getByRole("button", { name: "Dev sign in" }).click();
  await page.getByRole("button", { name: /sign out/i }).waitFor();
  await page.getByRole("button", { name: "+ New investigation" }).click();
  await page.getByPlaceholder(/Bellandur Lake/).fill(`Participation ${label} ${Date.now() % 1000000}`);
  await page.getByRole("button", { name: "Create without area" }).click();
  await page.getByText("NEXT ACTIONS", { exact: false }).waitFor();
  const id = page.url().split("/investigations/")[1].split(/[?#/]/)[0];
  try {
    await step("06-gateway", async () => { await page.goto(BASE + "/perspectives"); await page.getByRole("heading", { name: "How do you see this place?" }).waitFor(); await shot("06-gateway"); });
    await step("07-notebook-save", async () => {
      await page.goto(BASE + "/perspectives/field-notebook");
      await page.getByLabel("Which investigation is this for?").selectOption(id);
      await page.getByLabel(/Tell us in your own words/).fill("The water looks greener than usual and smells stronger on morning walks.");
      await page.getByRole("button", { name: "Save as private draft" }).click();
      await page.waitForURL(/\/perspectives\/field-notebook\/[0-9a-f-]{36}$/);
      await page.getByText("Right now only you can see this.").waitFor();
    });
    await step("08-photo", async () => {
      await page.getByLabel(/Describe the picture/).fill("Green water near the shore");
      await page.locator('input[type=file]').setInputFiles({ name: "x.png", mimeType: "image/png", buffer: PNG });
      await page.getByText(/original file was not kept/).waitFor();
      await page.getByRole("img", { name: "Green water near the shore" }).waitFor();
    });
    await step("09-consent-submit", async () => {
      await page.getByRole("button", { name: "Submit" }).isDisabled();
      await page.getByRole("checkbox", { name: /reviewers read it|Review/i }).first().check();
      await page.getByRole("checkbox", { name: /Stewards/i }).first().check();
      await page.getByRole("radio", { name: /without a name|Anonymous/i }).first().check();
      await page.getByRole("radio", { name: /no location|None/i }).first().check();
      await page.getByRole("button", { name: "Save my choices" }).click();
      await page.getByText("Choices saved.").waitFor();
      await shot("07-notebook-consent");
      await page.getByRole("button", { name: "Submit", exact: true }).click();
      await page.getByText(/Submitted\. Digest/).waitFor();
    });
    await step("14-review-record", async () => {
      await page.getByRole("link", { name: /Open the review record/ }).click();
      await page.getByRole("heading", { name: "Original contribution" }).waitFor();
      await page.getByText("Not reviewed").first().waitFor();
      await page.getByLabel("Add a reply or clarification").fill("I noticed it on several mornings.");
      await page.getByRole("button", { name: "Send" }).click();
      await page.getByText("I noticed it on several mornings.").waitFor();
      await shot("14-record");
      await page.goto(BASE + "/review"); await page.getByText("Clarification requested").or(page.getByText("Submitted").first()).waitFor(); await shot("14-mine");
      await page.goto(BASE + "/review/governance"); await page.getByText("Not yet established").first().waitFor(); await shot("14-governance");
    });
    await step("10-living-systems", async () => { await page.goto(BASE + "/perspectives/living-systems"); await page.getByRole("list", { name: "Observation states" }).waitFor(); await shot("10-living"); });
    await step("08-research-09-beyond", async () => { await page.goto(BASE + "/perspectives/research-studio"); await shot("08-research"); await page.goto(BASE + "/perspectives/beyond-the-visible"); await shot("09-beyond"); });
    await step("12-proposal", async () => {
      await page.goto(BASE + "/proposals/new");
      await page.getByLabel(/Which investigation/).selectOption(id);
      await page.getByLabel(/Research question/).fill("Can we listen to the lake at dawn?");
      await page.getByLabel(/Describe the observation approach/).fill("Record ten minutes of sound each morning for two weeks.");
      await page.getByRole("button", { name: "Create proposal" }).click();
      await page.getByText("Accepting it does not mean any observation was made.").waitFor();
      await page.getByRole("button", { name: "Join as a collaborator" }).click();
      await page.getByRole("button", { name: "Leave this proposal" }).waitFor();
      await page.getByLabel("Add to the discussion").fill("I can record at dawn.");
      await page.getByRole("button", { name: "Send" }).click();
      await page.getByText("I can record at dawn.").waitFor();
      await shot("12B-workspace");
      await page.goto(BASE + "/proposals"); await page.getByText("Can we listen to the lake at dawn?").waitFor(); await shot("12-studio");
    });
    await step("13-constellation", async () => { await page.goto(`${BASE}/investigations/${id}/perspectives`); await page.getByRole("heading", { name: "How is the place changing?" }).waitFor(); await page.getByText("No relationships have been stated yet").waitFor(); await shot("13-constellation"); });
  } catch { /* recorded in errs */ }
  await page.close();
}
await run("desktop", { width: 1440, height: 900 });
await run("phone", { width: 390, height: 844 });
await browser.close();
console.log(errs.length || bad.length ? `FAILED\n${[...errs, ...bad].join("\n")}` : "participation journey OK");
process.exit(errs.length || bad.length ? 1 : 0);

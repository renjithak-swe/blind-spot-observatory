// Real-stack journey (no mocked API): guest Screens 03->04->05->11, then signed-in saved area -> 04/05/11,
// desktop and phone screenshots into $OUT. Usage (repo root, stack + Vite up): node .claude/skills/run-bso/journey.mjs
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
const webDir = fileURLToPath(new URL("../../../apps/web/", import.meta.url));
const { chromium } = createRequire(webDir)("@playwright/test");
const BASE = process.env.BSO_URL ?? "http://localhost:5173";
const OUT = process.env.OUT ?? "docs/product/fidelity/phaseA";
mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch();
const errs = [];
async function run(label, viewport) {
  const page = await browser.newPage({ viewport });
  page.on("pageerror", (e) => errs.push(`${label}: ${e}`));
  const shot = (n) => page.screenshot({ path: `${OUT}/${label}-${n}.png`, fullPage: true });
  // guest, via the real map -> place flow
  await page.goto(BASE + "/map");
  await page.getByRole("textbox").first().fill("Agara Lake Bengaluru");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(4000);
  await shot("02-map");
  for (const [n, path, heading] of [["04-guest", "/explore/blind-spots", "Blind Spot Explorer"], ["05-guest", "/explore/ways-of-knowing", "Many Ways of Knowing"], ["11-guest", "/explore/question-lab", "What makes you curious?"]]) {
    await page.goto(BASE + path);
    await page.getByRole("heading", { name: heading }).waitFor();
    await page.waitForTimeout(1500);
    await shot(n);
  }
  // signed in, saved investigation
  await page.goto(BASE + "/investigations");
  await page.getByPlaceholder("Dev username").fill(`journey-${Date.now() % 100000}`);
  await page.getByRole("button", { name: "Dev sign in" }).click();
  await page.getByRole("button", { name: /sign out/i }).waitFor();
  await page.getByRole("button", { name: "+ New investigation" }).click();
  await page.getByPlaceholder(/Bellandur Lake/).fill(`Journey ${label} ${Date.now() % 1000000}`);
  await page.getByRole("button", { name: "Create without area" }).click();
  await page.getByText("NEXT ACTIONS", { exact: false }).waitFor();
  const id = page.url().split("/investigations/")[1].split(/[?#/]/)[0];
  for (const [n, seg, heading] of [["04-saved", "blind-spots", "Blind Spot Explorer"], ["05-saved", "ways-of-knowing", "Many Ways of Knowing"], ["11-saved", "question-lab", "What makes you curious?"]]) {
    await page.goto(`${BASE}/investigations/${id}/${seg}`);
    await page.getByRole("heading", { name: heading }).waitFor();
    await page.waitForTimeout(2000);
    await shot(n);
  }
  // Question Lab: first question, no observable property, explicit save
  await page.getByLabel("Write it in your own words").fill("Why does the lake look different in different satellite images?");
  await page.getByRole("button", { name: "Save question →" }).click();
  await page.getByText(/Saved as version/).waitFor();
  await shot("11-saved-after");
  await page.close();
}
try { await run("desktop", { width: 1600, height: 900 }); await run("phone", { width: 390, height: 844 }); }
catch (e) { console.error("journey FAILED", e.message); process.exitCode = 1; }
finally { await browser.close(); if (errs.length) { console.error(errs.join("\n")); process.exitCode = 1; } }

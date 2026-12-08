// Drives the running BSO web app (http://localhost:5173) through one real user flow:
// dev sign-in -> create an investigation -> open it. Screenshots land in $OUT (default /tmp/bso-run).
//
//   node .claude/skills/run-bso/driver.mjs [flow | shot <path>]      (from the repo root)
//
// ESM resolves bare imports from this file's directory, not the cwd, so @playwright/test is
// loaded explicitly from apps/web/node_modules (installed by `npm ci` there).
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

const webDir = fileURLToPath(new URL("../../../apps/web/", import.meta.url));
const { chromium } = createRequire(webDir)("@playwright/test");

const BASE = process.env.BSO_URL ?? "http://localhost:5173";
const OUT = process.env.OUT ?? "/tmp/bso-run";
mkdirSync(OUT, { recursive: true });
const [cmd = "flow", arg] = process.argv.slice(2);

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1360, height: 860 } });
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
const shot = async (name) => {
  const path = `${OUT}/${name}.png`;
  await page.screenshot({ path });
  console.log("screenshot", path);
};

try {
  if (cmd === "shot") {
    await page.goto(BASE + (arg ?? "/investigations"));
    // never "networkidle": the app keeps requests open, so that wait always times out
    await page.locator("main, #root").first().waitFor();
    await page.waitForTimeout(2000);
    await shot("page");
  } else {
    await page.goto(BASE + "/investigations");
    await page.getByPlaceholder("Dev username").fill(`driver-${Date.now() % 100000}`);
    await page.getByRole("button", { name: "Dev sign in" }).click();
    await page.getByRole("button", { name: /sign out/i }).waitFor();
    console.log("signed in");
    await page.getByRole("button", { name: "+ New investigation" }).click();
    // slugs are unique across all users and derived from the title: make every run's title unique
    const title = `Driver run ${new Date().toISOString().slice(0, 19)} ${Math.random().toString(36).slice(2, 6)}`;
    await page.getByPlaceholder(/Bellandur Lake/).fill(title);
    await shot("01-create-form");
    await page.getByRole("button", { name: "Create without area" }).click();
    await page.getByText(title).first().waitFor();
    console.log("created", title);
    await page.getByText("NEXT ACTIONS", { exact: false }).waitFor();
    await shot("02-created");
  }
  if (errors.length) throw new Error("page errors: " + errors.join(" | "));
  console.log("driver: ok");
} catch (e) {
  await shot("failure").catch(() => {});
  console.error("driver: FAILED", e.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}

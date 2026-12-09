// Real-stack journey: reviewer side of M09 plus relationships and withdrawal (no mocked API).
// Owner submits two contributions (API, bearer token); a steward (DB grant, local dev stack only) assigns a reviewer;
// the reviewer signs in through the UI, sees the queue, replies and records "needs revision"; the owner sees
// "Clarification requested", states a relationship in Screen 13, then requests withdrawal and the reviewer loses access.
// Usage (repo root, stack + Vite up): node .claude/skills/run-bso/journey-review.mjs
import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
const webDir = fileURLToPath(new URL("../../../apps/web/", import.meta.url));
const { chromium } = createRequire(webDir)("@playwright/test");
const BASE = process.env.BSO_URL ?? "http://localhost:5173";
const API = process.env.BSO_API ?? "http://localhost:8000";
const OUT = process.env.OUT ?? "docs/product/fidelity/phaseB-E";
mkdirSync(OUT, { recursive: true });
const tag = String(Date.now() % 1000000);
const names = { owner: `own-${tag}`, rev: `rev-${tag}`, steward: `stw-${tag}` };
const tok = {};
for (const [k, u] of Object.entries(names)) tok[k] = (await (await fetch(`${API}/api/v1/auth/token`, { method: "POST", body: new URLSearchParams({ username: u }) })).json()).access_token;
const call = async (who, method, path, body) => {
  const r = await fetch(API + path, { method, headers: { Authorization: `Bearer ${tok[who]}`, ...(body ? { "Content-Type": "application/json" } : {}) }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(`${method} ${path} -> ${r.status} ${await r.text()}`);
  return r.status === 204 ? null : r.json();
};
const sql = (q) => execFileSync("docker", ["exec", "infra-db-1", "psql", "-U", "bso", "-d", "bso", "-tAc", q]).toString().trim();
const actorId = (n) => sql(`select id from bso.actor where display_name = '${n}' order by created_at desc limit 1`);
sql(`insert into bso.role_grant (actor_id, role) values ('${actorId(names.steward)}', 'STEWARD')`);
const inv = (await call("owner", "POST", "/api/v1/investigations", { slug: `rv-${tag}`, title: `Review journey ${tag}`, questions: ["How is the lake changing?"] })).investigation_id;
const submit = async (text, pathway) => {
  const cid = (await call("owner", "POST", "/api/v1/contribution-drafts", { investigation_id: inv, contribution_type: "OBSERVATION", epistemic_class: "SITUATED", content: pathway ? { pathway: "field_notebook", motive: "CHANGED", account: text } : { account: text } })).contribution_id;
  await call("owner", "POST", `/api/v1/contributions/${cid}/consent`, { permitted_purposes: ["REVIEW", "INVESTIGATION_DISPLAY"], permitted_audiences: ["STEWARDS", "INVESTIGATION_MEMBERS"], attribution_policy: "ANONYMOUS", spatial_precision_policy: "NONE" });
  await call("owner", "POST", `/api/v1/contributions/${cid}/submit`);
  return cid;
};
const a = await submit("The lake looks greener on morning walks.", true);
const b = await submit("Satellite water index looks unchanged.", false);
await call("steward", "POST", `/api/v1/investigations/${inv}/reviewer-assignments`, { actor_id: actorId(names.rev), reviewer_role: "Local ecologist" });

const browser = await chromium.launch();
const errs = [];
const signIn = async (user, viewport = { width: 1440, height: 900 }) => {
  const page = await browser.newPage({ viewport });
  page.on("pageerror", (e) => errs.push(`${user}: ${e}`));
  page.on("response", (r) => { if (r.url().includes("/api/") && r.status() >= 500) errs.push(`${r.status()} ${r.url()}`); });
  await page.goto(BASE + "/investigations");
  await page.getByPlaceholder("Dev username").fill(user);
  await page.getByRole("button", { name: "Dev sign in" }).click();
  await page.getByRole("button", { name: /sign out/i }).waitFor();
  return page;
};
const step = async (page, name, fn) => { try { await fn(); console.log("ok  ", name); } catch (e) { errs.push(`${name}: ${String(e).split("\n")[0]}`); await page.screenshot({ path: `${OUT}/FAIL-${name.replace(/\W+/g, "-")}.png`, fullPage: true }); } };

const rev = await signIn(names.rev);
await step(rev, "reviewer queue", async () => {
  await rev.goto(BASE + "/review/queue");
  await rev.getByText("you review as: Local ecologist").first().waitFor();
  await rev.screenshot({ path: `${OUT}/14-queue.png`, fullPage: true });
});
await step(rev, "reviewer reply and outcome", async () => {
  await rev.goto(`${BASE}/review/contributions/${a}`);
  await rev.getByLabel("Add a reply or clarification").fill("Was this on one visit or several?");
  await rev.getByRole("button", { name: "Send" }).click();
  await rev.getByText("Was this on one visit or several?").waitFor();
  await rev.getByRole("button", { name: /Review history/ }).click();
  await rev.getByRole("button", { name: "+ Submit review" }).click();
  await rev.locator("select.form-select").first().selectOption("NEEDS_REVISION");
  await rev.locator("textarea.form-textarea").first().fill("Please clarify the observation period.");
  await rev.getByRole("button", { name: "Submit review" }).click();
  await rev.getByText("Please clarify the observation period.").waitFor();
  await rev.screenshot({ path: `${OUT}/14-reviewer-view.png`, fullPage: true });
});
const own = await signIn(names.owner);
await step(own, "owner sees clarification requested", async () => {
  await own.goto(BASE + "/review");
  await own.getByText("Reviewer asks for clarification").first().waitFor();   // the latest review outcome, shown to the contributor
  await own.getByText("Not reviewed").first().waitFor();   // the other, unreviewed contribution keeps its own state
  await own.goto(`${BASE}/review/contributions/${a}`);
  await own.getByText("Please clarify the observation period.").waitFor();
  await own.getByText("Was this on one visit or several?").waitFor();
  await own.screenshot({ path: `${OUT}/14-owner-clarification.png`, fullPage: true });
});
await step(own, "state a relationship", async () => {
  await own.goto(`${BASE}/investigations/${inv}/perspectives`);
  await own.getByRole("heading", { name: "State a relationship" }).waitFor();
  const sel = own.locator("form select");
  await sel.nth(0).selectOption({ index: 1 });
  await sel.nth(1).selectOption("CHALLENGES");
  await sel.nth(2).selectOption({ index: 1 });
  await own.getByLabel("Why do you see this relationship?").fill("Satellite index and walkers disagree");
  await own.getByRole("button", { name: "Add relationship" }).click();
  await own.getByRole("img", { name: /Knowledge constellation/ }).locator("line").first().waitFor({ state: "attached" });
  await own.screenshot({ path: `${OUT}/13-with-relationship.png`, fullPage: true });
});
await step(own, "withdrawal removes reviewer access", async () => {
  await own.goto(`${BASE}/review/contributions/${b}`);
  await own.getByRole("tab", { name: "Withdrawal" }).click();
  await own.getByRole("button", { name: "Request withdrawal" }).click();
  await own.getByText(/Withdrawal requested\. Others/).waitFor();
  const q = await call("rev", "GET", "/api/v1/review/queue");
  if (q.some((x) => x.id === b)) throw new Error("reviewer still sees a withdrawn-on-request contribution");
  await own.screenshot({ path: `${OUT}/14-withdrawal.png`, fullPage: true });
});
await browser.close();
console.log(errs.length ? `FAILED\n${errs.join("\n")}` : "review journey OK");
process.exit(errs.length ? 1 : 0);

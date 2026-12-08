// M01-S4: the browser session is an HttpOnly cookie. No credential is written to web storage,
// state changes send the CSRF token from GET /auth/session, and provider errors show fixed text.
import { expect, test } from "@playwright/test";
import { mockApp } from "./fixtures";

const SIGNED_IN = { authenticated: true, methods: { oidc: true, dev: false }, csrf_token: "csrf-e2e",
  actor: { id: "a1", display_name: "Participant" } };

test("sign out sends the CSRF token; nothing is kept in web storage", async ({ page }) => {
  const rec = await mockApp(page, { "GET /api/v1/auth/session": SIGNED_IN, "GET /api/v1/investigations": [] });
  const logout: (string | undefined)[] = [];
  await page.route("**/api/v1/auth/logout", (route) => {
    logout.push(route.request().headers()["x-csrf-token"]);
    return route.fulfill({ json: { logout_url: null } });
  });
  await page.goto("/investigations");
  await expect(page.getByText("Participant")).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect.poll(() => logout).toEqual(["csrf-e2e"]);
  const stored = await page.evaluate(() => [localStorage.length, sessionStorage.length]);
  expect(stored).toEqual([0, 0]);
  expect(rec.unmocked.filter((k) => k.includes("/auth/"))).toEqual([]);
});

test("provider sign-in is a same-origin navigation to the BFF login", async ({ page }) => {
  await mockApp(page, { "GET /api/v1/auth/session": { authenticated: false, methods: { oidc: true, dev: false } },
    "GET /api/v1/investigations": [] });
  let target = "";
  await page.route("**/api/v1/auth/login**", (route) => { target = route.request().url(); return route.abort(); });
  await page.goto("/investigations?x=1");
  await expect(page.getByPlaceholder("Dev username")).toHaveCount(0);  // dev sign-in off
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect.poll(() => target).toContain("/api/v1/auth/login?return_to=%2Finvestigations%3Fx%3D1");
  expect(new URL(target).origin).toBe(new URL(test.info().project.use.baseURL ?? "").origin);
});

test("provider error text is never shown, only fixed messages", async ({ page }) => {
  await mockApp(page, { "GET /api/v1/investigations": [] });
  await page.goto("/investigations?auth_error=%3Cimg%20src%3Dx%3E");
  await expect(page.getByRole("alert")).toHaveText("Sign-in failed. Please try again.");
  await page.goto("/investigations?auth_error=account_disabled");
  await expect(page.getByRole("alert")).toHaveText("This account is disabled.");
});

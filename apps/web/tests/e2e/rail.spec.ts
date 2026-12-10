import { expect, test } from "@playwright/test";
import { mockApp } from "./fixtures";

const RAIL = [["Explore", "/map"], ["Investigate", "/explore/blind-spots"], ["Contribute", "/perspectives"], ["Stewardship", "/review/governance"], ["Learn", "/atlas"]] as const;

for (const from of ["/map", "/perspectives"]) {
  test(`every rail link from ${from} reaches its own screen and is marked current`, async ({ page }) => {
    await mockApp(page, {});
    for (const [label, path] of RAIL) {
      await page.goto(from);
      const link = page.getByRole("link", { name: label, exact: true });
      await link.click();
      await expect(page).toHaveURL(new RegExp(`${path}$`));
      await expect(page.getByRole("link", { name: label, exact: true })).toHaveAttribute("aria-current", "page");
    }
  });
}

test("the atlas says nothing is published and draws no pins", async ({ page }) => {
  await mockApp(page, {});
  await page.goto("/atlas");
  await expect(page.getByRole("status")).toContainText("Nothing is published");
  await expect(page.getByRole("region", { name: "Legend" })).toContainText("never imply an absence");
  await expect(page.locator(".maplibregl-canvas")).toBeVisible();
  await expect(page.locator(".maplibregl-marker")).toHaveCount(0);
});

test("stewardship shows the lifecycle beside what governance exists today", async ({ page }) => {
  await mockApp(page, {});
  await page.goto("/review/governance");
  await expect(page.getByRole("region", { name: "Contribution lifecycle" })).toContainText("Context-appropriate review");
  await expect(page.getByRole("region", { name: "Governance transparency" })).toContainText("Not yet established");
});

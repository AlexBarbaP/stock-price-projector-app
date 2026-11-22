import { expect, test } from "@playwright/test";

test("shell shows Backend ready", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Backend ready")).toBeVisible();
});

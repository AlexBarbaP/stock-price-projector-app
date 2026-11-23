import { expect, test } from "@playwright/test";

// Fake credentials for the throwaway gate stack only.
const IDENTIFIER = "owner@example.com";
const PASSWORD = ["smoke", "test", "pass", "phrase"].join("-");

test("shell shows Backend ready", async ({ page }) => {
  await page.goto("/");
  // A fresh stack has no account yet, so the first visit lands on Register.
  const heading = page.getByRole("heading", { name: "Create your account" });
  const ready = page.getByText("Backend ready");
  await expect(heading.or(ready)).toBeVisible();
  if (await heading.isVisible()) {
    await page.getByLabel("E-mail or username").fill(IDENTIFIER);
    await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
    await page.getByLabel("Confirm password").fill(PASSWORD);
    await page.getByRole("button", { name: "Create account" }).click();
  }
  await expect(ready).toBeVisible();
});

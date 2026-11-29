import { expect, test } from "@playwright/test";
import { ensureLoggedIn } from "./support/auth";

test("shell shows the Dashboard", async ({ page }) => {
  // Every page needs a session; a fresh stack registers the account first.
  await ensureLoggedIn(page);
  await expect(page.getByRole("heading", { name: "Dashboard", level: 1 })).toBeVisible();
  // The Dashboard shows no backend status line; its tiles are the five designed ones.
  await expect(page.getByText("Backend ready")).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Portfolio value" })).toBeVisible();
});

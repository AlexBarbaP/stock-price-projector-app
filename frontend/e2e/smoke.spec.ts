import { expect, test } from "@playwright/test";
import { ensureLoggedIn } from "./support/auth";

test("shell shows Backend ready", async ({ page }) => {
  // Every page needs a session; a fresh stack registers the account first.
  await ensureLoggedIn(page);
  await expect(page.getByText("Backend ready")).toBeVisible();
});

import { expect, test } from "@playwright/test";
import { OWNER_IDENTIFIER, OWNER_PASSWORD, SESSION_COOKIE, ensureLoggedIn } from "./support/auth";

// Journey 1 (spec 01): register, log out, log in, reach the Dashboard and Settings, then
// simulate an expired session and return to the page the owner was on.
test("journey 1: register, log in, session expiry, return to page", async ({ page, context }) => {
  // Registration is open only on a fresh stack. If another journey registered first,
  // this file still proves the rest: the account exists and Register is closed.
  await page.goto("/register");
  const register = page.getByRole("heading", { name: "Create your account" });
  const login = page.getByRole("heading", { name: "Log in" });
  await expect(register.or(login)).toBeVisible();

  if (await register.isVisible()) {
    await page.getByLabel("E-mail or username").fill(OWNER_IDENTIFIER);
    await page.getByLabel("Password", { exact: true }).fill(OWNER_PASSWORD);
    await page.getByLabel("Confirm password").fill(OWNER_PASSWORD);
    await page.getByRole("button", { name: "Create account" }).click();
    // Registering starts no session: the owner logs in next.
    await expect(login).toBeVisible();
  }

  // Register is only for the first visit; afterwards it redirects to Login.
  await page.goto("/register");
  await expect(login).toBeVisible();
  await expect(page).toHaveURL(/\/login/);

  // Log in (also proves the Secure cookie is accepted over http://127.0.0.1).
  await ensureLoggedIn(page);
  await expect(page.getByRole("heading", { name: "Dashboard", level: 1 })).toBeVisible();
  await expect(page).toHaveURL(/\/$/);

  // Log out, then log in again from Login.
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(login).toBeVisible();
  await page.getByLabel("E-mail or username").fill(OWNER_IDENTIFIER);
  await page.getByLabel("Password").fill(OWNER_PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard", level: 1 })).toBeVisible();

  // Open Settings.
  // Scoped to the sidebar: the first-run card on the Dashboard also links to Settings.
  await page
    .getByRole("navigation", { name: "Main" })
    .getByRole("link", { name: "Settings" })
    .click();
  await expect(page).toHaveURL(/\/settings/);
  await expect(page.getByRole("heading", { name: "Settings", level: 1 })).toBeVisible();

  // Simulate expiry: save the cookie, end that session through the API, restore the dead cookie.
  const saved = (await context.cookies()).filter((c) => c.name === SESSION_COOKIE);
  expect(saved).toHaveLength(1);
  const ended = await page.request.post("/api/v1/auth/logout");
  expect(ended.ok()).toBe(true);
  await context.clearCookies();
  await context.addCookies(saved);

  // Act on the page: the call answers 401, so the app goes to Login with the notice.
  // The current password is deliberately wrong, so even if the session were still live
  // the submit could not change the real password.
  await page.getByLabel("Current password").fill(`${OWNER_PASSWORD}-wrong`);
  await page.getByLabel("New password", { exact: true }).fill(`${OWNER_PASSWORD}-new`);
  await page.getByLabel("Confirm new password").fill(`${OWNER_PASSWORD}-new`);
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(login).toBeVisible();
  await expect(page.getByText("Your session expired. Log in again to continue.")).toBeVisible();
  await expect(page).toHaveURL(/redirect=%2Fsettings|redirect=\/settings/);

  // Log in again and return to the saved path.
  await page.getByLabel("E-mail or username").fill(OWNER_IDENTIFIER);
  await page.getByLabel("Password").fill(OWNER_PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page).toHaveURL(/\/settings$/);
  await expect(page.getByRole("heading", { name: "Settings", level: 1 })).toBeVisible();
});

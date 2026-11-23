import { expect, type Page } from "@playwright/test";

// Fixed fake credentials for the throwaway gate stack only.
export const OWNER_IDENTIFIER = "owner@example.com";
export const OWNER_PASSWORD = ["smoke", "test", "pass", "phrase"].join("-");

// Name of the session cookie (SESSION_COOKIE in the identity module's HTTP adapter).
export const SESSION_COOKIE = "spp_session";

/** Opens `path` with a live session: registers the account if registration is open,
 * then logs in if the app sends the visit to Login. Every page but Login and Register
 * needs a session, so journeys start here. */
export async function ensureLoggedIn(page: Page, path = "/"): Promise<void> {
  await page.goto(path);
  const register = page.getByRole("heading", { name: "Create your account" });
  const login = page.getByRole("heading", { name: "Log in" });
  const signedIn = page.getByRole("button", { name: "Log out" });
  await expect(register.or(login).or(signedIn)).toBeVisible();

  if (await register.isVisible()) {
    await page.getByLabel("E-mail or username").fill(OWNER_IDENTIFIER);
    await page.getByLabel("Password", { exact: true }).fill(OWNER_PASSWORD);
    await page.getByLabel("Confirm password").fill(OWNER_PASSWORD);
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(login).toBeVisible();
  }
  if (await login.isVisible()) {
    await page.getByLabel("E-mail or username").fill(OWNER_IDENTIFIER);
    await page.getByLabel("Password").fill(OWNER_PASSWORD);
    await page.getByRole("button", { name: "Log in" }).click();
  }
  await expect(signedIn).toBeVisible();
}

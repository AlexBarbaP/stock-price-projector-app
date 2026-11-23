# 06: E2E journey 1: register, log in, session expiry, return to page

**Spec:** docs/specs/01-account-access.md (Grill Decisions override the body)
**Plan:** docs/plans/01-account-access/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** A Playwright journey that `make gate` runs against the throwaway stack. It registers the account on the fresh stack, logs out, logs in, reaches the Dashboard and opens Settings. Then it simulates expiry (Grill Decision 15: save the cookie, end that session through the API, restore the dead cookie), acts, lands on Login with the expiry notice, logs in again and returns to Settings. The ticket also adds the shared `ensureLoggedIn` helper that later journeys use.

**Blocked by:** 05

**Status:** open

- [ ] `frontend/e2e/journey-1-access.spec.ts` covers every step above and asserts the visible states: Register only on the first visit; `/register` redirects afterwards; the Dashboard is the landing page; the expiry notice text; the return to the saved path
- [ ] `frontend/e2e/support/auth.ts` exports `ensureLoggedIn(page)` with fixed fake credentials (identifier `owner@example.com`; a password that gitleaks does not flag); `smoke.spec.ts` uses it
- [ ] Journeys stay order-independent: each spec file calls `ensureLoggedIn`, so whichever file runs first registers
- [ ] The `Secure` cookie works over `http://127.0.0.1:<WEB_PORT>` in Chromium (a potentially trustworthy origin). If it does not, raise a hard stop instead of dropping the flag
- [ ] `make gate` passes locally with e2e green
- [ ] Doc-writer: manual note on what journey 1 covers and how expiry is simulated

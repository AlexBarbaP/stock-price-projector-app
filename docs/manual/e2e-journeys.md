# Browser journeys (gate)

`make gate` drives a throwaway copy of the app in Chromium. The scripts live in `frontend/e2e/`. They use fake credentials (`owner@example.com`) and never touch your real stack or data. This page is for the owner checking what the gate proves.

## Journey 1: access (`journey-1-access.spec.ts`)

It walks the whole account-access flow of spec 01 and checks what is visible at each step:

1. Open `/register`. On a fresh stack the "Create your account" screen shows; the journey registers the account. Registering starts no session, so Login follows.
2. Open `/register` again. Registration is closed, so the app redirects to Login. Register shows only on the first visit.
3. Log in. The Dashboard is the landing page. This also proves the session cookie (flagged `Secure`) works over plain `http://127.0.0.1:<WEB_PORT>` in Chromium.
4. Log out, land on Login, log in again.
5. Open Settings from the main menu.
6. Let the session expire (see below), act on the page, and land on Login with the notice "Your session expired. Log in again to continue."
7. Log in again. The app returns to Settings, the page the owner was on.

If another journey ran first and already registered the account, the journey skips the registration step and still checks the rest.

## How expiry is simulated

Waiting 30 minutes is not practical, so the journey ends the session itself:

1. It saves the session cookie (`spp_session`).
2. It calls the log-out endpoint through the API, which ends that session on the server.
3. It clears the browser cookies and restores the saved, now dead, cookie. The browser looks logged in, but the server knows nothing of the session.
4. On Settings it submits the change-password form with a deliberately wrong current password. The server answers 401 because there is no live session, and the app goes to Login with the expiry notice and remembers `/settings`.

The wrong password is on purpose: if the session were somehow still live, the server would refuse the change (wrong current password) and the real password would stay as it is. The journey would then fail at the Login check.

## Journey 2: valuation (`journey-2-valuation.spec.ts`)

It walks spec 08 with fake data. It adds "Fake Growth Fund" itself, removes it at the end, and so leaves nothing for other journeys:

1. Track "Fake Growth Fund" (XETR, FAKEG.DE) and wait for its history to show "Complete".
2. Open the Symbol, choose the 3M sell window. "Suggested for a 3-month window: 3Y" shows and the 3Y period is selected.
3. All four models, a suggested limit sell price, the gauge and its label (Overpriced, On price or Underpriced) show.
4. Switch the period to Max: the figures move (the models learn from the whole history), all four models still show, and the gauge still has a label. The window is not changed after the switch.
5. The comparison table shows the Accuracy headers (Hit rate, Median error, Samples), and the first model row ("Log-linear trend channel") must show a measured percentage such as "66,7%" in those columns; an empty state ("Not enough history (N)" or "n/a") there fails the journey. The same check runs again after the switch to Max.

Like the Wallet journey it needs `MARKET_DATA_PROVIDER=fake` and is skipped otherwise.

## Journey 3: withdrawal plan (`journey-3-withdrawal-plan.spec.ts`)

It records a suggested sale from the plan screen (spec 10). It uses "Fake Steady Fund", which is never underpriced, so the plan suggests a sale on any day:

Setup and cleanup page through all transactions and symbols, so a long list does not hide the fund.

1. Track "Fake Steady Fund" (XETR, FAKES.DE) from Symbols and wait for "Complete".
2. Through the API, add a buy of 1000 shares and set the year's target (the year comes from the server). If the year had a target, it is read first. The journey then waits until this month's plan includes the Steady Fund.
3. Open Withdrawal plan. The current month shows **Record sale of Fake Steady Fund**.
4. Press it. The sheet is locked to sell with the Symbol prefilled. Save. "Sale recorded." shows and the sheet closes.
5. Progress and the current month change.
6. In the Wallet, the sell of Fake Steady Fund shows.

A `finally` removes the fund's transactions and the Symbol and puts a previous target back. A year has no delete, so a target that did not exist before stays on the throwaway stack. Like the others it needs `MARKET_DATA_PROVIDER=fake` and is skipped otherwise.

## Journey: Next-year preview (`journey-next-year-preview.spec.ts`)

It walks spec 15 (see [Year switcher and the Next-year preview](withdrawal.md#year-switcher-and-the-next-year-preview)). It needs no Symbol or market data, so it runs under any provider (unlike journey 3).

1. Read next year from `GET /api/v1/withdrawal/years` and any target it already has.
2. In Settings > Withdrawal, choose next year, enter a Yearly target of 24000 and save ("Settings saved"), then wait until the API reports 24000.00.
3. Open Withdrawal plan. The **Plan year** switcher shows next year, not selected.
4. Click next year. The address gets `view=next-year`; twelve month rows show 2.000,00 each, the total row and the Yearly target show 24.000,00, and the advice notice is visible.
5. Reload. The tab and its twelve rows are still there.

Timing (F36): the click to twelve rows must take under 1 s. The test measures inside the page, so Playwright's retry back-off and round trips do not count: a script clicks the tab and polls on `requestAnimationFrame` until the preview table (`table[aria-label^="Next-year preview"]`, `tbody tr`) has twelve rows, then returns the elapsed time. The count is scoped to that table so other tables on the page do not count.

A `finally` puts a previous next-year target back. A year has no delete, so a target that did not exist before stays on the throwaway stack.

## Shared helper

`frontend/e2e/support/auth.ts` exports `ensureLoggedIn(page)` and the fake credentials. Every journey file calls it first, so they run in any order: whichever runs first registers the account, the others log in.

## Journey: Wallet (`journey-wallet.spec.ts`)

It walks spec 04 end to end with fake data:

1. Track the fake listing "Fake World Fund" (XETR, FAKE.DE) from Symbols. If a rerun finds it already tracked, it carries on.
2. On Wallet, record a buy of 10 at 100 and a sell of 4 at 110. The holdings table shows 6 shares and a cost basis of 600,00.
3. Edit the buy to 12 shares. Holdings show 8 shares and 800,00.
4. Try to sell 50. The form stays open and says "You hold 8 shares on ...; you can't sell 50." Cancel.
5. Delete the sell. Holdings show 12 shares, value 1.200,00.
6. Open the Dashboard. The value tile shows the same total.

### Running it

The journey needs the offline market data provider (two fake EUR listings: "Fake World Fund", XETR, FAKE.DE, flat price 100, and "Fake Growth Fund", ISIN ZZTEST000012, XETR, FAKEG.DE, a seeded random walk since 2012-01-02; and a third listing, "Fake Steady Fund", ISIN ZZTEST000020, XETR, FAKES.DE, whose history counts back from today in a steady uptrend and so is never underpriced; [ADR 0033](../adr/0033-selectable-fake-market-data-provider.md)). Run:

```
MARKET_DATA_PROVIDER=fake make gate
```

`scripts/gate.sh` does not set the variable yet. Under a plain `make gate` this journey is skipped, not failed, until the owner adds it to the script.

# 20 Wallet e2e waits for the add confirmation by its text (cleanup fix-forward)

Task 03-19 removed the add confirmation's `aria-label="Symbol added"` (review finding n16), so the status's accessible name is now its visible text: "Added {name} ({exchange}, {ticker})." `frontend/e2e/journey-wallet.spec.ts:40` still waits for `getByRole("status", { name: "Symbol added" })`, and the full gate for spec 05 M1 failed on it at 4d10217.

## Acceptance criteria

- The Wallet journey waits for the status by its visible text, e.g. `getByRole("status").filter({ hasText: \`Added ${FUND}\` })`, with no aria-label added back to the component.
- `MARKET_DATA_PROVIDER=fake make gate` passes all Playwright tests in the worktree.
- `make check` green.

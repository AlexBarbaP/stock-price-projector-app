# 10-11 Withdrawal frontend tidy (cleanup)

Built from spec 10 leftovers (`python3 scripts/backlog_report.py leftovers 10`, items n13, n17, n18, n19, n20). Frontend and e2e.

## What to do

- n17: Settings > Withdrawal must not lock out when `GET /withdrawal/plan` fails; take the current year from a cheap source that cannot trigger a recalculation (e.g. `GET /withdrawal/years/{year}` with the server's year, or a small endpoint) or fall back gracefully. Test the failure path.
- n18: one sale-line component and one nothing-to-sell component shared by the plan page and the Dashboard tile, with the same wording ("Withdrawn X of Y", proceeds "(≈ € A)" in both, or one agreed form); € signs in the manual example (doc-writer).
- n19: the record-sale / transaction sheet (`frontend/src/features/wallet/TransactionFormSheet.tsx`) uses the shared `parseDecimalInput` (Dutch rules: "1.500" = 1500, comma decimals) for shares, price and fees, and prefills values in Dutch display ("61,23"). Keep the Wallet's existing behaviour tests green and add tests for "1.500" and "61,23".
- n20: journey 3 pages through transactions and symbols in setup/cleanup; asserts the month's amount is covered by the Steady Fund before looking for the button; the sheet's default trade date comes from the server's today (e.g. the plan's year/month plus a server date field if available — otherwise record the decision); rename the advice component to `AdviceNotice` as spec 11's plan expects, or record the name in the plan via the close task.
- n13 (docs): box3.md allowance error message (doc-writer).

## Acceptance criteria

- Each item done with a test, or recorded as a decision with its reason.
- `make check` passes; `MARKET_DATA_PROVIDER=fake make gate` passes (journey 3 changed).

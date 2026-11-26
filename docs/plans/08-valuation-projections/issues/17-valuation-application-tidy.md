# 08-17 Valuation application tidy and the Monte Carlo path cap (cleanup)

Built from spec 08 leftovers (`python3 scripts/backlog_report.py leftovers 08`, items n7, n10, n11, n22, n23, n26/n31, n30, n41). Backend; the API may change (run `make codegen`).

## What to do

- n26/n31 (owner decision recorded for task 14: cap the settings maximum at 50,000 paths): lower the Monte Carlo paths maximum in `ValuationSettings` to 50,000 so every allowed setting meets the 1 s P1 budget; extend the P1 timing test (or add one) to the maximum allowed paths; settings validation returns 422 above it. Existing stored settings above 50,000 are out of scope (single owner, none stored).
- n10: the projection response carries the Symbol's currency (from marketdata); fix the "euro" docstring.
- n11: move "no period means the suggested period" from the HTTP adapter into `ProjectSymbol`.
- n7: prove one price query per projection with an explicit query count; keep history closes as Decimal (no float round trip).
- n22: settings tidy (drop unused `ValuationSettingsBody.of`, one section mapping, derive constants from the model modules, `GetValuationSettings` returns a result type, 422 field pointer for whole-document rules).
- n23: optimistic version check on settings PUT (a stale `settings_version` gives 409).
- n41: the `PricesUpdated` handler uses `subscribe_many` and deduplicates Symbol IDs, so catch-up and the daily job run the models once per Symbol.
- n30: a `ProjectSymbol` test with all four models in the consensus, Monte Carlo's contribution pinned by value with a fixed seed; restore the strength of `test_projection_uses_the_stored_weights`.

## Acceptance criteria

- Each item above is done (with a test) or recorded as a decision with its reason.
- `make check` passes; codegen diff committed if the API changed.

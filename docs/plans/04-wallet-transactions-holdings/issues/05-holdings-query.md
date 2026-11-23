# 05: Holdings per Symbol and totals at the latest prices, with data age

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** The `LatestPrices` port and its adapter over `MarketdataApi.latest_prices`, the `HoldingValuation` domain service (current value, unrealized € and %, totals with account-level fees in fees paid, `incomplete` when a held Symbol has no price, oldest `prices_as_of`; rounding once at the end), `GetHoldings` / `GetHolding` reading all ledger rows in one query and prices and names in one batch call each, and `GET /holdings`, `GET /holdings/{symbolId}`. Closed positions (zero shares) stay listed with their realized gain.

**Blocked by:** 02

**Status:** open

- [ ] Unit tests with hand-typed numbers: the Grill Decision 2 example at €125 gives value €1,875.00, unrealized €225.00 and 13.64 %; a two-Symbol portfolio plus a €3 account fee gives hand-computed totals; a Symbol without a price gives no value and `incomplete: true`; a closed position shows realized gain and zero value.
- [ ] Unrealized % with a zero cost basis is empty, not an error.
- [ ] `GET /holdings` runs a constant number of queries for 1 and for 30 held Symbols (N+1 detector) and makes one `latest_prices` and one `symbol_summaries` call.
- [ ] API tests: per-Symbol rows, totals, data age per row and `prices_as_of`; unknown Symbol → 404.
- [ ] `make codegen` run and the diff committed.
- [ ] Doc-writer: manual page explaining each holdings figure (fees outside the cost basis, gains before fees).

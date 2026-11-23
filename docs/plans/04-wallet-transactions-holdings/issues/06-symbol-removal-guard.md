# 06: "Symbol in use?" query and `marketdata`'s removal guard

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** `SymbolInUse` in `portfolio` and `PortfolioApi.symbol_in_use(symbol_id)` (the first `PortfolioApi` implementation registered for other modules); in `marketdata`, the outbound port `SymbolUsage` and its adapter calling `PortfolioApi`, wired into `RemoveSymbol`, which refuses with a 409 problem ("This symbol has transactions and can't be removed") when the Symbol is in use.

**Blocked by:** 02

**Status:** open

- [ ] Use-case tests in `marketdata` with a fake `SymbolUsage`: in use → refused, no event; not in use → removed.
- [ ] API test (real Postgres, both modules): record a buy, `DELETE /symbols/{id}` → 409 problem; delete the transaction, removal succeeds.
- [ ] `marketdata` reaches `portfolio` only through `app.portfolio.application.api` (import-linter passes).
- [ ] `make codegen` run if the OpenAPI changed.
- [ ] Doc-writer: context map relationship (marketdata asks portfolio's published query); manual note on removing a Symbol.

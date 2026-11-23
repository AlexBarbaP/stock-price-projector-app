# 02: Baseline per year through the API

**Spec:** docs/specs/11-plan-outcomes.md (Grill Decisions override the body)
**Plan:** docs/plans/11-plan-outcomes/plan.md ("Contracts with other specs" is binding)

**What to build:** `GET /api/v1/withdrawal/baseline?cursor=&limit=` lists one item per year with sales, latest first. A `BaselineComparison` query reads sells from `PortfolioApi.cash_flows` and closes through `MarketdataApi.adjusted_close_series_batch` (one call per page), picks each month's first trading-day close and calls the pure function.

**Blocked by:** 01

**Status:** open

- [ ] Adds `adjusted_close_series_batch(symbol_ids, period)` to `marketdata`'s published interface (one query) if spec 12 has not already; `adjusted_close_series` unchanged
- [ ] Outbound ports in `withdrawal` with adapters over `PortfolioApi` and `MarketdataApi`; fakes in tests
- [ ] Cursor pagination over years with the platform maximum page size; session required; problem details on a bad cursor or limit
- [ ] Tests at seam 3 against a real database with fake portfolio and market-data interfaces: Grill Decision 12's example through the API, empty list, current year partial; N+1 detector passes with 5 symbols
- [ ] `make codegen` diff committed

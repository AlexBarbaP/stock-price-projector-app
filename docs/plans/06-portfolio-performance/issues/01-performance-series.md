# 01: Performance series: domain function, query, read adapter and endpoint

**Spec:** docs/specs/06-portfolio-performance.md (Grill Decisions override the body)
**Plan:** docs/plans/06-portfolio-performance/plan.md ("Contracts with other specs" is binding)

**What to build:** in `portfolio`:

- a pure domain function that turns dated transactions and per-Symbol close series into a daily series, from the first transaction to today. Each point has shares held per Symbol × the last close on or before the day, net invested (Grill Decision 1), and the difference in € and %;
- the `PortfolioPerformance` query use case;
- the transaction read through spec 04's `cash_flows` read model (one query); if `cash_flows` lacks a field the series needs, extend it there;
- `GET /api/v1/performance`.

Prices come in one batch close-series read plus one latest-price batch from Market Data's published interface. Today's point uses the latest price (Grill Decision 4).

**Blocked by:** —

**Status:** open

- [ ] Domain function is pure (no I/O, clock or float). Values are decimal Money in EUR, rounded only at the boundary (ADR 0004); the difference % is computed on the server
- [ ] Net invested = buys × price + fees − (sells × price − fees), up to and including each day. Dividends and account-level fees are excluded
- [ ] A held Symbol with no close on or before a day adds nothing to that day and is listed in `missing_prices`. An empty wallet returns an empty series
- [ ] Prices come from `adjusted_close_series_batch` and `latest_prices` on `MarketdataApi` (spec 03): one call each
- [ ] Seam (a) tests with in-memory fakes, values worked by hand: a buy held over a weekend (carry-forward); a buy then a partial sale (net invested drops by the proceeds after fees); two Symbols with different trading calendars; a buy with fees plus a fee and a dividend that don't count; today's point using the latest price
- [ ] Seam (b) property tests (Hypothesis): last-day net invested = Σ buys with fees − Σ proceeds after fees; value is zero on days with no shares held
- [ ] Seam (c): the query against a real database, with the N+1 detector passing for more than three Symbols (one transaction query, one series query, one latest-price query)
- [ ] Seam (d) API tests: response shape, data age, 401 without a session
- [ ] `make codegen` run and committed
- [ ] Glossary: Portfolio value, Net invested. Manual updated, including the adjusted-close caveat (Grill Decision 7) (doc-writer)

# 06: Quotes, refresh interval, latest prices and data age, market data settings

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** The `quote` and `market_data_settings` tables (one additive migration; settings default 15 minutes and 18:30), `QuoteStore`, `MarketDataSettingsRepository`, `GetMarketDataSettings` / `UpdateMarketDataSettings` with `GET` and `PUT /settings/market-data` (interval 1–1440 minutes, job time HH:MM), `RefreshQuote` (`POST /symbols/{id}/quote/refresh`) and `RefreshAllQuotes` (`POST /symbols/quotes/refresh`): within the minimum interval they return the stored quote without a provider call; on a provider error they return the stored data flagged stale, never an error. `MarketdataApi.latest_prices` returns the newer of the stored quote and the last adjusted close with its data age (Clock). `GET /symbols/{id}` and `GET /symbols` show the latest price and data age. `RemoveSymbol` also deletes the quote.

**Blocked by:** 05

**Status:** open

- [ ] Use-case tests (fake provider, fixed Clock): a refresh 14:59 after the last one makes no provider call, 15:01 makes one; the interval follows the stored setting.
- [ ] Fallback: a provider error during refresh returns the stored quote (or last close) with its age and `stale: true`; a read never fails because of the provider.
- [ ] `latest_prices` picks the newer of quote and close, computes data age from the Clock, omits Symbols with no price, and runs one query for any batch size (N+1 detector).
- [ ] `RefreshAllQuotes` respects the interval per Symbol and loads Symbols and quotes in a constant number of queries.
- [ ] API tests: settings read and update, validation errors as 422 problems, refresh endpoints, latest price and data age on list and detail.
- [ ] `make codegen` run and the diff committed.
- [ ] Doc-writer: glossary Quote and Data age; manual entries for quote refresh and the Market data settings.

# 05: Price history store, background backfill, series reads

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** The `price_daily` table (additive migration), `PriceStore` with an idempotent upsert of `PriceBar`s and indexed range reads, the `BackfillPriceHistory` use case (`pending` → `backfilling` → `complete` with finished-at and `first_trading_date`, or `failed` with `PriceUpdateFailed` scope `backfill`), the in-process scheduler (APScheduler asyncio scheduler, `apscheduler` dependency) started in the app lifespan only when `MARKETDATA_SCHEDULER_ENABLED` is true, with `AddSymbol` queuing a one-off backfill job, resuming `pending`/`backfilling`/`failed` backfills at startup, `GetPriceSeries` and `GET /symbols/{id}/prices?from=&to=` (two parallel arrays, range clamped to first trading date and today), `MarketdataApi.adjusted_close_series` and `MarketdataApi.adjusted_close_series_batch`. `RemoveSymbol` also deletes the Symbol's price rows. The backfill job runs inside `reporting_unhandled_errors` from `app.platform` (spec 02).

**Blocked by:** 01

**Status:** open

- [ ] A completed backfill publishes `PricesUpdated(symbol_id, last_price_date)` through the outbox in the same transaction as its last write, so valuation labels a new Symbol without waiting for the daily job (needed by 08).
- [ ] Use-case tests (fake provider, fixed Clock): a backfill stores the full history from the first trading day and sets `complete`; a provider error sets `failed` and publishes `PriceUpdateFailed`; a second backfill stores no duplicates.
- [ ] Property test (Hypothesis): after any sequence of upserts, including duplicates and gaps, the stored series has one row per date and reads back sorted.
- [ ] `adjusted_close_series` runs one query per Symbol and period; `adjusted_close_series_batch` runs one query for any number of Symbols (N+1 detector / `query_budget`).
- [ ] Repository tests on real Postgres: range reads use the primary key (Symbol, day); prices round-trip at 4 dp.
- [ ] API tests: range-bounded reads, `from` after `to` → 422 problem, unknown Symbol → 404 problem; `GET /symbols/{id}` shows the backfill state.
- [ ] The scheduler is off in tests; the app starts and stops cleanly with it on.
- [ ] `make codegen` run and the diff committed.
- [ ] Every scheduler job in this ticket runs inside `reporting_unhandled_errors`; a test proves an exception in a job is reported through `NotificationsApi.report_unhandled_error` (fake) and doesn't stop the scheduler.
- [ ] Doc-writer: glossary Price history and Backfill; manual entry on the backfilling state.

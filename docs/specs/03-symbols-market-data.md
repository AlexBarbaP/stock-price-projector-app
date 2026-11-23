---
id: "03"
title: Symbols and market data
depends_on: ["02", "D02", "D04"]
prd_refs: [F5, F6, F7, F8, F9, F31, F33, F34, F36, A13, A14, A10, P2]
modules: [marketdata, notifications]
---
# 03 — Symbols and market data

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

Everything the app does (holdings value, valuation, the withdrawal plan) depends on prices. The owner holds European UCITS ETFs listed on several exchanges. Free market-data APIs cover them unevenly and limit requests. The app needs:

- a way to find the exact listing the owner holds;
- the full daily history of each listing, kept up to date;
- a current delayed quote;
- a way to keep working when the data source fails.

## Solution

The `marketdata` module owns **Symbols** (ISIN + exchange + ticker) and their price history:

- **Search.** The owner searches by name, ticker or ISIN. Results show name, ISIN, exchange, ticker and currency. Only EUR listings can be added, and a non-EUR result says why it can't be (F5, F6).
- **History.** Adding a Symbol backfills its full daily history of adjusted closes from the first trading day (F7).
- **Quote.** A delayed quote is refreshed when a Symbol is opened, no more often than a configurable minimum interval (F8).
- **Provider boundary.** All provider access goes through one `MarketDataProvider` port. Its only adapter wraps Yahoo Finance via `yfinance` as an anti-corruption layer, with timeouts, retries with backoff and jitter, a circuit breaker and a daily request budget (A13).
- **Daily job.** An APScheduler job inside the API process runs after the European close (18:30 Europe/Amsterdam). On startup it catches up any missed trading days. A job-run table makes it idempotent per trading day, and it logs job metrics (A14).
- **Failure fallback.** When the provider fails, the app serves stored data, shows how old it is, and raises a notification through a domain event (F9, F31).

A basic **Symbol screen** shows the price-history chart (ECharts). Spec 08 adds the models and valuation to it.

## User Stories

1. As the owner, I want to search symbols by name, so that I can find an ETF without knowing its codes (F5).
2. As the owner, I want to search by ticker, so that I can find a listing I already know (F5).
3. As the owner, I want to search by ISIN, so that I find every listing of exactly the fund I hold (F5).
4. As the owner, I want each result to show name, ISIN, exchange, ticker and currency, so that I can pick the exact listing I hold (F5).
5. As the owner, I want the same ETF on two exchanges shown as two separate results, so that I add the listing my broker actually holds (Key concepts: Symbol).
6. As the owner, I want to add a chosen EUR listing to my Symbols, so that the app tracks it (F5, F6).
7. As the owner, I want a non-EUR result shown but disabled, with the reason, so that I understand why I can't add it (F6).
8. As the owner, I want to be told when a Symbol is already added, so that I don't add a duplicate.
9. As the owner, I want the full daily price history stored when I add a Symbol, starting from the fund's first trading day, so that the models can use the whole record (F7).
10. As the owner, I want closes adjusted for splits and distributions, so that history isn't distorted by payouts (F7).
11. As the owner, I want to see that a backfill is in progress, and when it finished, so that I know when the history is complete.
12. As the owner, I want prices updated automatically every trading day after the European close, so that the data stays current without my effort (F7, F31).
13. As the owner, I want missed daily updates caught up when I start the app, so that a laptop shut at 18:30 doesn't leave gaps.
14. As the owner, I want the daily update to run at most once per trading day, so that restarts don't waste provider requests.
15. As the owner, I want a delayed current quote when I open the app or a Symbol, so that I see an up-to-date price (F8).
16. As the owner, I want quotes refreshed no more often than a minimum interval I can set, so that the provider's limits aren't exceeded (F8).
17. As the owner, I want the app to keep working on stored data when the provider fails or hits its limit, so that an outage doesn't block me (F9).
18. As the owner, I want to see how old the data is wherever prices show, so that I know when I'm looking at stale prices (F9).
19. As the owner, I want a notification when a data update fails, so that I know the prices are stale (F9, F31).
20. As the owner, I want failures retried with backoff and a circuit breaker, so that a brief glitch heals by itself and a long outage doesn't hammer the provider (A13).
21. As the owner, I want a daily request budget below the provider's limit, so that the app is never blocked by the provider (A13).
22. As the owner, I want the provider replaceable without touching the domain, so that if Yahoo breaks I can move to another source (A13; Stack: fallback).
23. As the owner, I want a basic Symbol screen with a price-history chart, so that I can see a Symbol's record (F17 partially, F33).
24. As the owner, I want to zoom the price chart over decades of daily points smoothly, so that long histories stay usable (F36).
25. As the owner, I want a list of my Symbols with last price and data date, so that I can see what's tracked.
26. As the owner, I want to remove a Symbol I added by mistake, so that the list stays clean.
27. As the owner, I want each job run's duration, symbols updated, symbols failed and provider calls used logged, so that I can diagnose problems (A14).
28. As the owner, I want my own ISINs tried against Yahoo early in this spec, so that coverage gaps surface before other features depend on them (Stack risks).
29. As the owner, I want the Symbol screen to load in under a second, so that browsing feels instant (F36).

## Implementation Decisions

- **Module:** `marketdata`, hexagonal (A2).
- **Aggregates and value objects:**
  - `Symbol` aggregate: SymbolId (shared kernel), ISIN (shared kernel), exchange, ticker, name, Currency, first trading date, backfill state.
  - Invariant: currency must be EUR to be added (F6). The domain rejects other currencies with a reason.
  - `PriceHistory`: daily `(date, adjusted close)` rows per Symbol. It's stored as rows and isn't loaded as an aggregate for reads (A4).
  - `Quote`: price, as-of timestamp, fetched-at.
  - Prices are decimals at the storage boundary (A10).
- **Ports:**
  - Outbound: `MarketDataProvider` (search, daily history from a date, delayed quote), returning Market Data domain types only. The Yahoo adapter maps `yfinance` responses (ACL) and owns timeouts, retries with backoff and jitter, the circuit breaker and the request-budget accounting.
  - Also outbound: `SymbolRepository`, `PriceReadModel`, `JobRunRepository`, Clock.
  - Inbound use cases: `SearchSymbols`, `AddSymbol` (creates the Symbol and triggers the backfill), `RemoveSymbol`, `RefreshQuote` (respects the minimum interval), `UpdateDailyPrices` (the job step).
- **Published application interface (A6), for 04, 08 and 10:**
  - "latest price and data age for Symbol IDs" (batch);
  - "adjusted close series for a Symbol and a DateRange", in one query per Symbol and period (P2).
- **Daily job:**
  - An inbound scheduler adapter (APScheduler in the API process). It runs at 18:30 Europe/Amsterdam (configurable) and catches up missed trading days on startup.
  - A job-run table keyed by trading day and job makes it idempotent.
  - It calls `UpdateDailyPrices`. Per Symbol, it publishes `PricesUpdated` (for 12) or `PriceUpdateFailed`.
  - Metrics are logged per run with a job correlation ID (A14).
- **Domain events published:**
  - `SymbolAdded` and `SymbolRemoved`.
  - `PricesUpdated` (Symbol, last price date).
  - `PriceUpdateFailed` (Symbol or whole run, reason, data age).
  - `ProviderUnavailable` (circuit open or budget exhausted).
  - The `notifications` module subscribes to the failure and unavailable events and raises a notification (F9, F31).
- **Fallback (F9):** reads always come from stored data. Provider failure never fails a read, and the response carries the data date or age.
- **Schema:**
  - The `marketdata` schema holds `symbol` (unique on ISIN + exchange + ticker), `price_daily` (primary key Symbol + date, so range scans are indexed), `quote`, `job_run`, the request-budget counter, and its outbox (from 02).
  - All migrations are additive.
- **REST endpoints (`/api/v1`):**
  - `GET /symbols/search?q=`: provider results, with a `can_add` flag and reason.
  - `GET /symbols`: tracked, paginated.
  - `POST /symbols`: add by the selected listing.
  - `DELETE /symbols/{id}`.
  - `GET /symbols/{id}`: details, latest quote and data age.
  - `GET /symbols/{id}/prices?from=&to=`: the series, bounded by range.
  - `POST /symbols/{id}/quote/refresh`.
- **Settings owned:** minimum quote refresh interval (F8) and daily job time. They're shown in a "Market data" section of Settings.
- **Frontend:**
  - A Symbols list with search-and-add.
  - The basic Symbol screen: header with name, ISIN, exchange, ticker, quote and data-age badge, plus an ECharts price chart with zoom.
  - A data-age badge component reused by later specs.
- **Removal rule:** removing a Symbol that a later module references (transactions in 04) must be refused by that module's rule. In this spec removal is unrestricted, and 04 adds the guard (see Open Questions).

## Testing Decisions

- **Seams (proposed — confirm in grill):**
  1. The `marketdata` application use cases with a fake `MarketDataProvider` and a fixed Clock: search, add, refresh interval, fallback, job idempotency and catch-up.
  2. The Yahoo adapter against recorded responses (`pytest-recording` / vcrpy). Never the live API in tests. The sandbox reaches Yahoo only to record.
  3. The HTTP API.
- **Unit:**
  - EUR-only rule with its reason.
  - Quote refresh respects the minimum interval.
  - Catch-up computes the missed trading days.
  - Job-run idempotency.
  - Circuit breaker opens and closes.
  - Budget exhaustion falls back to stored data.
- **Property-based:** after any sequence of daily updates (including duplicates and gaps), the stored series has one row per trading date and is sorted.
- **Integration:**
  - Adapter mapping of search, history and quote from cassettes, including a non-EUR listing, an unknown ISIN and a provider error.
  - Repositories and price range reads against real Postgres.
  - The price series for a period loads in one query (N+1 detector).
- **API:** search, add (EUR and non-EUR), duplicate add, range-bounded price reads, problem details.
- **Event flow:** `PriceUpdateFailed` produces a notification through 02's infrastructure.
- **Early probe:** a one-off recording run against the owner's ISINs (from a gitignored list), with the coverage findings recorded in an ADR. The cassettes are anonymised as needed (W23). ISINs of public funds aren't personal data, but holdings must not appear.

## Acceptance Criteria

- [ ] Search by name, ticker and ISIN returns name, ISIN, exchange, ticker and currency. Non-EUR results can't be added and show the reason.
- [ ] Adding a Symbol stores its full daily adjusted-close history from the first trading day.
- [ ] The daily job runs after 18:30 Europe/Amsterdam, catches up missed trading days on startup, runs at most once per trading day, and logs duration, symbols updated and failed, and provider calls used.
- [ ] The delayed quote refreshes on open, no more often than the configured minimum interval.
- [ ] On provider failure or budget exhaustion, the app serves stored data with its age and creates a notification.
- [ ] Timeouts, retries with backoff and jitter, the circuit breaker and the daily budget are in the adapter. Domain code never imports `yfinance` (architecture test).
- [ ] The basic Symbol screen shows the price chart with zoom and the data-age badge.
- [ ] The owner's ISINs have been probed, with findings in an ADR.
- [ ] Glossary terms Symbol, Price history, Quote and Data age are added. The context map shows `marketdata` publishing to `notifications`.

## Out of Scope

- Model bands, the comparison table and the gauge on the Symbol screen → 08.
- Recalculating plans and scores after the daily update, and limit-price and label-change alerts → 12.
- Stooq, OpenFIGI or EODHD adapters (only if Yahoo fails, as a new spec or leftover).
- Real-time prices (Functionality non-goals).

## Open Questions for the Grill

1. **Default minimum quote refresh interval?** *Recommendation:* 15 minutes.
2. **Daily request budget number?** *Recommendation:* start at 500 calls per day and tune after the probe (Architecture risk table).
3. **How are trading days determined for catch-up?** *Recommendation:* weekdays. A day the provider returns no bar for is simply skipped and not retried.
4. **Backfill synchronous or in the background?** *Recommendation:* in the background via the job runner, with progress state on the Symbol. The screen shows "backfilling".
5. **Can a Symbol be removed once transactions reference it?** *Recommendation:* no. 04 refuses removal while transactions exist. In 03, removal is allowed.
6. **What does the Symbols list live under in navigation?** F33 has no separate Symbols screen. *Recommendation:* a Symbols list and search page reached from the Wallet and Dashboard. Flag it in the grill as a small addition to F33.

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above.

1. **Market data settings.** The minimum quote refresh interval is an owner setting, default 15 minutes. The daily job time is an owner setting too, default 18:30 Europe/Amsterdam. Both live in a single-row settings table in the `marketdata` schema, are served at `GET /api/v1/settings/market-data` and `PUT /api/v1/settings/market-data` (proposed — owner to confirm at plan review), and are edited in the "Market data" section of Settings. Changing the job time reschedules the job at once (proposed — owner to confirm at plan review).
2. **Daily request budget.** 500 provider calls per Europe/Amsterdam calendar day, a configuration value (not an owner setting), tuned after the ISIN probe. One call is one `MarketDataProvider` port method invocation that reaches the provider (proposed — owner to confirm at plan review). The counter is stored in the `marketdata` schema so a restart doesn't reset it.
3. **Trading days.** Weekdays (Monday to Friday) in Europe/Amsterdam, with no holiday calendar. A weekday for which the provider returns no bar is skipped: not retried, not an error.
4. **Backfill in the background.** `AddSymbol` stores the Symbol with backfill state `pending` and returns at once. A background job (the in-process scheduler) runs `BackfillPriceHistory`, which moves the state `pending` → `backfilling` → `complete` (with finished-at) or `failed`. The Symbol screen and list show "backfilling". A `pending`, `backfilling` or `failed` backfill is resumed at startup and by the daily job (proposed — owner to confirm at plan review).
5. **Removal.** In this spec `RemoveSymbol` is unrestricted and deletes the Symbol's stored prices and quote with it (proposed — owner to confirm at plan review). Removal is refused once transactions exist: spec 04 adds the guard. `RemoveSymbol` asks through an outbound port `SymbolUsage` in `marketdata`, whose adapter calls `portfolio`'s published `symbol_in_use` query. The refusal is a 409 problem.
6. **Navigation.** A Symbols list and search page at `/symbols`, reached from the Dashboard ("Search symbols") and from the Wallet (the Wallet link arrives with spec 04). It's not a top-level navigation item. This is a small addition to F33, already in design D04.
7. **ISIN probe.** The owner pastes ISINs at build time into a git-ignored probe file. The probe runs against Yahoo only to record. Only the coverage findings (an ADR) and anonymised cassettes are committed, never holdings (no quantities, amounts or positions anywhere). The probe is its own task: its implementer raises a hard stop (`python3 scripts/backlog_check.py raise ...`) to ask the owner for the ISINs. No other task depends on it.
8. **Test seams.**
   1. The `marketdata` application use cases with a fake `MarketDataProvider`, a fixed Clock and in-memory repositories: search, add, backfill, refresh interval, fallback to stored data, catch-up, job idempotency, budget and breaker outcomes as the use cases see them.
   2. The Yahoo adapter against recorded responses (`pytest-recording` / `vcrpy`), never the live API. Recording happens only when an implementer runs with an explicit record mode, against the allowlisted Yahoo hosts.
   3. The HTTP API against real Postgres (testcontainers), with the fake provider injected and the scheduler disabled.
   Plus: repositories against real Postgres; the stored-series property test; Vitest + Testing Library for the frontend with the generated client mocked. No Playwright journey in this spec (proposed — owner to confirm at plan review).
9. **Resilience parameters.** Per call: 10 s timeout, at most 3 attempts, exponential backoff with full jitter from 1 s capped at 30 s. The circuit breaker opens after 5 consecutive failed calls and half-opens after 15 minutes. Breaker state is in memory; the budget counter is persisted. All of it lives in the Yahoo adapter (proposed — owner to confirm at plan review).
10. **Events.** `SymbolAdded`, `SymbolRemoved`; `PricesUpdated` per Symbol and trading day (Symbol ID, trading day, last price date), as the body says; plus `DailyPricesUpdated` once per trading-day run, with fields `trading_day`, `symbol_ids` (the Symbols updated), `is_latest` (true for the newest day of a catch-up run) and `job_run_id` — spec 12 recalculates on it; `PriceUpdateFailed` once per job run with failures and once per failed backfill, carrying the Symbol IDs, a reason code and the data age; `ProviderUnavailable` (reason `circuit_open` or `budget_exhausted`) once per breaker opening and once per day for the budget. `notifications` turns `PriceUpdateFailed` and `ProviderUnavailable` into notifications whose text names Symbols and dates, never prices.
11. **Catch-up and idempotency.** At startup and at each scheduled time, the job computes the trading days due since the last successful run, up to the latest weekday whose job time has passed in Europe/Amsterdam. Missed days are processed oldest first, one run per trading day, each with its own `job_run` row and its own `DailyPricesUpdated` (`is_latest` true only on the newest). One history request per Symbol, from its last stored date + 1, is made by the first run of a catch-up and its bars are stored for every due day, so later runs of the same catch-up need no provider call (proposed — owner to confirm at plan review). A `job_run` row per (job, trading day) records status, timings and counts; a `succeeded` row means that day is skipped. A failed run is retried at the next start or scheduled time. A run that fails for some Symbols still succeeds; those Symbols catch up on the next run because their history request starts from their own last stored date.
12. **Quote refresh.** The Symbol screen calls `POST /symbols/{id}/quote/refresh` when it opens. The Dashboard and Wallet call a batch `POST /symbols/quotes/refresh` for all tracked Symbols (proposed — owner to confirm at plan review). Within the minimum interval both return the stored quote without a provider call. The latest price is the newer of the stored quote and the last adjusted close; its data age is Clock now − its as-of time.
13. **Published interface (`MarketdataApi` in `app.marketdata.application.api`, async).**
    - `latest_prices(symbol_ids) -> Mapping[SymbolId, LatestPrice]`: one query for the batch. `LatestPrice` has `symbol_id`, `price: Money`, `as_of: datetime`, `source` (`quote` or `close`) and `data_age: timedelta`.
    - `adjusted_close_series(symbol_id, period: DateRange) -> PriceSeries`: one query per Symbol and period. `PriceSeries` has `symbol_id`, `currency` and `points: Sequence[PricePoint]` (`day: date`, `close: Decimal`), sorted by day.
    - `adjusted_close_series_batch(symbol_ids, period: DateRange) -> Mapping[SymbolId, PriceSeries]`: several Symbols over one period in one query (spec 12's daily recalculation, spec 06's performance).
    - `symbol_summaries(symbol_ids) -> Mapping[SymbolId, SymbolSummary]`: the Symbol name lookup by IDs, one query; `SymbolSummary` has `symbol_id`, `isin`, `exchange`, `ticker`, `name`, `currency`, `backfill_state` (specs 04 and 12 need names; 04 also uses it as the "is it tracked?" check).
    Spec 07's "last close on or before 1 January" and spec 11's "first trading-day close of each month" are read from `adjusted_close_series`.
14. **Search and add.** The query needs at least 2 characters and returns at most 20 listings. Each result carries `can_add`, a `reason` ("Only EUR listings can be added") when it can't be added, and the existing `symbol_id` when it's already added. A duplicate add is a 409 problem. `AddSymbol` re-resolves the chosen listing at the provider, so a client can't bypass the EUR rule (proposed — owner to confirm at plan review).
15. **Price series endpoint.** `GET /symbols/{id}/prices?from=&to=` returns the range as two parallel arrays (dates, closes), not paginated; the range is bounded by the Symbol's first trading date and today (proposed — owner to confirm at plan review).
16. **Scheduler.** APScheduler's asyncio scheduler runs inside the API process, started in the app lifespan only when `MARKETDATA_SCHEDULER_ENABLED` is true (default true, false in tests) (proposed — owner to confirm at plan review).
17. **Dependencies and hosts named for the hard-stop check.** Runtime: `yfinance`, `apscheduler`, `tzdata`. Dev: `pytest-recording`, `vcrpy`. Frontend: `echarts`. Allowed hosts today are `query1.finance.yahoo.com` and `query2.finance.yahoo.com`; if `yfinance` needs another host (for example its cookie host), that's a host hard stop for the owner (proposed — owner to confirm at plan review).
18. **Numbers.** Adjusted closes and quotes are stored as `NUMERIC` with 4 decimal places (ADR 0004). Provider floats are converted once in the adapter with `from_model_float` and `round_price`.

## Further Notes

- `yfinance` is unofficial (Stack risks). The probe in this spec is the earliest point to detect missing UCITS listings or ISIN search gaps.
- If the probe fails badly, adding a fallback adapter is a new external service, so it's a hard stop (W14).

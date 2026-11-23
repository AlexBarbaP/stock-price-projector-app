# Plan: 03 Symbols and market data

**Spec:** [docs/specs/03-symbols-market-data.md](../../specs/03-symbols-market-data.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

Built on specs 01 (session-protected `/api/v1`, app shell, Dashboard tile grid, Settings sections) and 02 (`EventPublisher` port, per-module outbox and inbox, dispatcher, `notifications` handlers). Designs: D02 (Dashboard "Search symbols" entry, Settings "Market data" section) and D04 (Symbols page, basic Symbol screen).

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Backend: Symbols, search, Yahoo adapter, price history, quotes, the daily job, the ISIN probe | 2010 |
| M2 | Resilience and failure notifications; Symbols page, Symbol screen and the Market data settings section | 1380 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | symbol-registry | Symbol aggregate, add/list/get/remove, provider port, published interface skeleton | — | standard | | ✓ | 380 | M1 |
| 02 | symbol-search | Search by name, ticker or ISIN with the EUR rule | 01 | standard | | | 150 | M1 |
| 03 | yahoo-adapter | Yahoo Finance adapter (ACL) on recorded responses | 01 | standard | | | 300 | M1 |
| 04 | isin-probe | Probe the owner's ISINs against Yahoo, findings ADR | 03 | standard | | | 50 | M1 |
| 05 | price-history-backfill | Price history store, background backfill, series reads | 01 | standard | | ✓ | 380 | M1 |
| 06 | latest-prices-quote | Quotes, refresh interval, latest prices and data age, market data settings | 05 | standard | | ✓ | 330 | M1 |
| 07 | daily-price-job | Daily job: scheduler, trading days, catch-up, job runs, metrics, events | 05 | standard | | ✓ | 420 | M1 |
| 08 | provider-resilience | Retries, circuit breaker, daily budget, stored-data fallback | 03, 06, 07 | standard | | ✓ | 350 | M2 |
| 09 | failure-notifications | Notifications for price update failures and provider outages | 07, 08 | standard | | | 150 | M2 |
| 10 | symbols-page | Symbols list and search-and-add page, data-age badge | 02, 06 | standard | ✓ | | 380 | M2 |
| 11 | symbol-screen | Basic Symbol screen: header, quote, price chart with zoom, backfilling and stale states | 10, 05 | standard | ✓ | | 380 | M2 |
| 12 | market-data-settings-ui | "Market data" Settings section | 06, 07, 10 | standard | ✓ | | 120 | M2 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

Five tasks change the schema (01, 05, 06, 07, 08); the W9 limit runs them one at a time, which the 01 → 05 → 06/07 → 08 chain mostly does anyway. Ticket 04 needs the owner (hard stop for the ISINs); nothing depends on it.

## Shared contract for tickets 01–12

Binding names; tickets use them exactly.

### Domain and application (`app.marketdata`)

| Name | Kind | Notes |
| --- | --- | --- |
| `Symbol` | aggregate | `symbol_id: SymbolId`, `isin: ISIN`, `exchange`, `ticker`, `name`, `currency: Currency`, `first_trading_date: date \| None`, `backfill_state` (`pending`, `backfilling`, `complete`, `failed`), `backfill_finished_at`. Constructor rejects a non-EUR currency with `NonEurListingError` ("Only EUR listings can be added"). |
| `Listing` | value object | A provider search result: `isin`, `exchange`, `ticker`, `name`, `currency`. |
| `PriceBar` | value object | `day: date`, `adjusted_close: Decimal` (4 dp). |
| `Quote` | value object | `price: Money`, `as_of: datetime`, `fetched_at: datetime`. |
| `TradingCalendar` | domain service | `trading_days_between(start, end)` (weekdays), `due_trading_days(last_succeeded, now_local, job_time)` oldest first. Pure. |
| `MarketDataProvider` | outbound port | `search(query) -> list[Listing]`, `resolve(isin, exchange, ticker) -> Listing`, `daily_history(ticker, from_day) -> list[PriceBar]`, `quote(ticker) -> Quote`. Raises `ProviderError` / `ProviderUnavailableError` only. |
| `SymbolRepository`, `PriceStore`, `QuoteStore`, `JobRunRepository`, `MarketDataSettingsRepository`, `RequestBudget` | outbound ports | One adapter each in `adapters/outbound/`. |
| `SymbolUsage` | outbound port | `symbol_in_use(symbol_id) -> bool`. Added by spec 04 ticket 06; 03's `RemoveSymbol` doesn't have it yet. |
| `AddSymbol`, `RemoveSymbol`, `ListSymbols`, `GetSymbol`, `SearchSymbols`, `BackfillPriceHistory`, `GetPriceSeries`, `RefreshQuote`, `RefreshAllQuotes`, `UpdateDailyPrices`, `GetMarketDataSettings`, `UpdateMarketDataSettings` | use cases | Inbound ports in `application/ports/inbound/`. |

### Published interface (`app.marketdata.application.api.MarketdataApi`, async)

| Method | Result | Ticket |
| --- | --- | --- |
| `symbol_summaries(symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolSummary]` | `SymbolSummary(symbol_id, isin, exchange, ticker, name, currency, backfill_state)`; the Symbol name lookup by IDs, one query; unknown IDs are absent | 01 |
| `added_symbol_ids() -> Sequence[SymbolId]` | Every added Symbol's ID, one query (used by 08's label board and 12's precompute) | 01 |
| `adjusted_close_series(symbol_id: SymbolId, period: DateRange) -> PriceSeries` | `PriceSeries(symbol_id, currency, points: Sequence[PricePoint(day, close: Decimal)])`, sorted, one query | 05 |
| `adjusted_close_series_batch(symbol_ids: Sequence[SymbolId], period: DateRange) -> Mapping[SymbolId, PriceSeries]` | One query for all Symbols over the period; a Symbol with no rows maps to an empty series | 05 |
| `latest_prices(symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]` | `LatestPrice(symbol_id, price: Money, as_of: datetime, source: "quote" \| "close", data_age: timedelta)`, one query for the batch; a Symbol with no price is absent | 06 |

### Events (published through 02's `EventPublisher`, `marketdata` outbox)

| Event | Payload | Ticket |
| --- | --- | --- |
| `SymbolAdded` | `symbol_id`, `isin`, `exchange`, `ticker` | 01 |
| `SymbolRemoved` | `symbol_id` | 01 |
| `PricesUpdated` | `symbol_id`, `trading_day`, `last_price_date`; one per Symbol updated in a trading-day run | 07 |
| `DailyPricesUpdated` | `trading_day`, `symbol_ids` (updated), `is_latest` (true for the newest day of a catch-up), `job_run_id`; one per trading-day run, oldest day first | 07 |
| `PriceUpdateFailed` | `scope` (`job_run` or `backfill`), `symbol_ids`, `reason` (code), `data_as_of` | 05 (backfill), 07 (job run) |
| `ProviderUnavailable` | `reason` (`circuit_open` or `budget_exhausted`), `until` | 08 |

### Schema (`marketdata`, additive migrations, one per schema ticket)

| Table | Ticket |
| --- | --- |
| `symbol` (unique `isin`, `exchange`, `ticker`), the module's `outbox` (created with 02's helper from `app.platform.events`) | 01 |
| `price_daily` (primary key `symbol_id`, `day`; `adjusted_close NUMERIC(18,4)`) | 05 |
| `quote` (primary key `symbol_id`), `market_data_settings` (single row) | 06 |
| `job_run` (id, unique `job` + `trading_day`; status, started, finished, counts) | 07 |
| `request_budget` (primary key `day`; `calls_used`) | 08 |

### REST (`/api/v1`, session required, problem details)

| Endpoint | Ticket |
| --- | --- |
| `POST /symbols`, `GET /symbols` (cursor page), `GET /symbols/{id}`, `DELETE /symbols/{id}` | 01 |
| `GET /symbols/search?q=` | 02 |
| `GET /symbols/{id}/prices?from=&to=` | 05 |
| `POST /symbols/{id}/quote/refresh`, `POST /symbols/quotes/refresh`, `GET /settings/market-data`, `PUT /settings/market-data` | 06 |

### Frontend

`frontend/src/features/marketdata/` holds the pages; `frontend/src/components/DataAgeBadge.tsx` is the reusable data-age badge (ticket 10). Routes: `/symbols` (ticket 10), `/symbols/$symbolId` (ticket 11).

## Contracts with other specs

**Consumed from 01:** the session-protected `/api/v1` router (new routes protected by default; the every-endpoint 401 test covers them), the authenticated layout and route guard, the Dashboard tile grid (ticket 10 adds a "Search symbols" entry point), the Settings shell with sections (ticket 12 adds "Market data").

**Consumed from 02:** `DomainEvent`, `EventPublisher` and `Subscription` from `app/ports/events.py`; the outbox-table helper from `app.platform.events` (ticket 01 creates `marketdata`'s outbox with it in its own migration); the in-process dispatcher, which owns the inbox, so handlers need no deduplication code; `RaiseNotification` in `notifications` (ticket 09 adds subscriptions for `PriceUpdateFailed` and `ProviderUnavailable`); and `reporting_unhandled_errors` from `app.platform`, which reports an unhandled error through `NotificationsApi.report_unhandled_error` (tickets 05 and 07 run every scheduler job — backfill, daily run, catch-up — inside it).

**Published for later specs:**

- `MarketdataApi.symbol_summaries`, `MarketdataApi.adjusted_close_series`, `MarketdataApi.adjusted_close_series_batch`, `MarketdataApi.latest_prices` (table above). Users: 04 (holdings, Symbol check), 05 (listing lookup), 06 and 07 (series), 08 and 09 (series), 10 and 11 (latest prices, series), 12 (batch series, names).
- Events `SymbolAdded`, `SymbolRemoved`, `PricesUpdated` (per Symbol), `DailyPricesUpdated` (per trading-day run; 12 recalculates when `is_latest` is true), `PriceUpdateFailed`, `ProviderUnavailable`.
- Outbound port `SymbolUsage` slot in `RemoveSymbol` for 04's guard.
- UI: `DataAgeBadge` (props: `asOf`, `dataAge`, `stale`) for 04's holdings and tile, 08's Symbol screen and 10's plan; the `/symbols/$symbolId` route that 08 extends below the chart (D04 leaves the space); the `/symbols` search page that 05's import links to for a missing listing.

## Coverage of the spec's acceptance criteria

| Acceptance criterion | Tickets |
| --- | --- |
| Search by name, ticker and ISIN with the listing fields; non-EUR can't be added, with the reason | 02, 03, 10 |
| Adding a Symbol stores its full daily adjusted-close history from the first trading day | 01, 03, 05 |
| Daily job after 18:30, catch-up on startup, once per trading day, metrics logged | 07 |
| Delayed quote refreshes on open, no more often than the minimum interval | 06, 11, 12 |
| On provider failure or budget exhaustion: stored data with its age, and a notification | 06, 08, 09 |
| Timeouts, retries, breaker and budget in the adapter; domain never imports `yfinance` (architecture test) | 03, 08 |
| Symbol screen with price chart, zoom and data-age badge | 10, 11 |
| Owner's ISINs probed, findings in an ADR | 04 |
| Glossary Symbol, Price history, Quote, Data age; context map `marketdata` → `notifications` | 01, 05, 06, 09 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | Where do the frontend pages land relative to the backend? | Vertical slices per ticket; backend first then UI | Backend tickets in M1, UI tickets in M2 | 01's shell and 02's notifications must exist first anyway; the W9 one-UI-task limit serialises UI work, so grouping it keeps M1 parallel. |
| 2026-11-23 | plan | How do API tests avoid Yahoo and the scheduler? | Static provider in `src`; fake in tests | Fake `MarketDataProvider` in `backend/tests/marketdata/fakes.py`, injected by a FastAPI dependency override; `MARKETDATA_SCHEDULER_ENABLED=false` in tests | No test reaches the network; no fake listings ship in the app. |
| 2026-11-23 | plan | What does spec 12 need from the daily job? | One `PricesUpdated` per run; per Symbol plus a per-day event | `PricesUpdated` per Symbol and `DailyPricesUpdated` per trading-day run (`is_latest`, `job_run_id`), catch-up oldest first, one run per day; plus `adjusted_close_series_batch` | Agreed with spec 12's planner, so 12's ticket 01 only verifies them. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |

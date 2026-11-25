# Plan: 03 Symbols and market data

**Spec:** [docs/specs/03-symbols-market-data.md](../../specs/03-symbols-market-data.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

Built on specs 01 (session-protected `/api/v1`, app shell, Dashboard tile grid, Settings sections) and 02 (`EventPublisher` port, per-module outbox and inbox, dispatcher, `notifications` handlers). Designs: D02 (Dashboard "Search symbols" entry, Settings "Market data" section) and D04 (Symbols page, basic Symbol screen).

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Backend: Symbols, search, Yahoo adapter, price history, quotes, the daily job, the ISIN probe | 2010 |
| M2 | Resilience and failure notifications; Symbols page, Symbol screen and the Market data settings section | 1380 |
| cleanup | Run-time tasks added during the build | 0 |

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
| 13 | backfill-scheduler | Backfill scheduler wiring | 05 | standard |  |  | 80 | M1 |
| 14 | m1-fixes | M1 fix-forward: close timing, bounded backfill, daily event per run | — | standard |  |  | 60 | M1 |
| 15 | m2-fixes | M2 fix-forward: search state after remove, reusable badge and formatters | — | standard | ✓ |  | 40 | M2 |
| 16 | yahoo-resilience-tidy | Yahoo adapter and resilience tidy | — | standard |  |  | 250 | cleanup |
| 17 | jobs-backfill-tidy | Daily job, backfill and marketdata backend tidy | 16 | standard |  |  | 350 | cleanup |
| 18 | failure-notifications-tidy | Failure notifications tidy and glossary | 16 | standard |  |  | 150 | cleanup |
| 19 | symbols-frontend-polish | Symbols, Symbol screen and notifications frontend polish | — | standard | ✓ |  | 250 | cleanup |
| 20 | wallet-e2e-add-confirmation | Wallet e2e waits for the add confirmation by its text | — | standard | ✓ |  | 5 | cleanup |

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
| 2026-11-24 | 01 | HTTP status for provider failures | 502/503\|500 | ProviderError 502, ProviderUnavailableError 503 (subclass) | Upstream failure vs unavailable; recorded from implementer report |
| 2026-11-24 | 01 | AddSymbol: duplicate check before or after provider resolve | before\|after | before | Avoids a provider call for a known duplicate; unique constraint backs it |
| 2026-11-24 | 01 | Symbol list cursor order | symbol ID (UUIDv7)\|name | symbol ID | UUIDv7 keeps insertion order; stable keyset |
| 2026-11-24 | 01 | POST /symbols response | SymbolView + Location\|empty 201 | SymbolView + Location | REST convention |
| 2026-11-24 | 01 | Where use cases live in marketdata | application/commands and application/queries\|application/ports/inbound | application/commands and application/queries | Matches identity and notifications; plan's ports/inbound wording yields to the existing module layout for tickets 02-12 |
| 2026-11-24 | 01 | Fix non-blocking 01-r1 N2 and N3 before landing? | fix now\|leftover | fix now | N2 can store the wrong fund; N3 gives ticket 10 a wrong generated type |
| 2026-11-24 | 01 | How does AddSymbol treat a provider-resolved listing whose ISIN differs from the request? | 502 problem;422 problem | 502 via ListingMismatchError (a ProviderError); only the ISIN is compared, exchange/ticker normalisation stays the adapter's job | The provider misbehaved, not the input; 502 already covers ProviderError in the shared contract. The non-EUR 422 is documented as plain ProblemDetails. |
| 2026-11-24 | 02 | Search provider failure status | 503 for all\|502 for ProviderError, 503 for unavailable | 503 for any ProviderError on search | Ticket says a provider failure on search is a 503; search has no stored fallback |
| 2026-11-24 | 02 | Reason text and already-added precedence | Already added wins\|non-EUR wins | Already added (reason 'Already added') takes precedence over the EUR rule; results are a plain list of ListingView | Ticket requires can_add false with symbol_id for tracked listings; a stored Symbol is always EUR anyway. Added SymbolReader.symbol_ids_of_listings (one IN-list query on isin, filtered in Python) |
| 2026-11-24 | 05 | How does BackfillPriceHistory commit in steps (backfilling visible before the provider call)? | one transaction; BackfillUnits port giving a scope per step | BackfillUnits port (SqlBackfillUnits) yielding symbols, prices and outbox publisher per transaction | The backfilling state must be visible while the provider is called, and PricesUpdated must commit with the last write. |
| 2026-11-24 | 05 | Shape of PricesUpdated and PriceUpdateFailed payloads, and the series response | trading_day required or optional; dates/closes arrays | PricesUpdated.trading_day optional (None for a backfill, ticket 07 sets it); PriceUpdateFailed.data_as_of is date\|None, reasons provider_error, provider_unavailable, no_history; series response is {dates, closes} with closes as Decimal strings | Matches the shared contract while letting 07 reuse the event; avoids floats for prices. |
| 2026-11-24 | 05 | Add the apscheduler dependency with uv add? | uv add; hand-edit pyproject and uv.lock; stop | stop on the scheduler part | uv add apscheduler was denied by the permission classifier; hand-editing the lock would work around the denial. |
| 2026-11-24 | 05 | 03-05 scheduler half blocked by refused apscheduler install | hold 05\|land 05 without scheduler, split wiring into 13 (parked) | land 05 without scheduler, split wiring into 13 (parked) | Owner said park blocked work and continue; storage, backfill use case and prices API are complete and tested |
| 2026-11-24 | 03 | Dependency installs refused by auto mode | allow installs\|httpx adapter\|park | park | Owner chose to park the task and continue with ready work |
| 2026-11-24 | 02 | Symbol search returns a plain list, not a cursor page | plain list capped at 20\|cursor page | plain list capped at 20 | Provider search has no paging; result count is capped at 20 |
| 2026-11-24 | 02 | Second review after the 03-02 fix round? | re-review\|skip | skip | Fix is one test, shown red with the lookup un-batched, exactly as the reviewer asked |
| 2026-11-24 | 05 | Implementer role check after repair rebase flags replayed doc-writer commit | violation\|accept | accept | Docs come from the doc-writer commit replayed by the rebase; the repair commit only regenerates the client |
| 2026-11-24 | 06 | How is a stored adjusted close dated when compared with a quote? | start of day UTC; end of day; exchange close time | Start of its day (UTC); a tie goes to the quote | Never yields a negative data age, and a quote taken on the close day counts as newer. No exchange calendar exists in this spec. |
| 2026-11-24 | 06 | Who stamps Quote.fetched_at, and does a provider error on RefreshAllQuotes stop the loop? | provider stamps, clock stamps; call every Symbol, stop on unavailable | RefreshQuote/RefreshAllQuotes stamp fetched_at with the Clock; after a ProviderUnavailableError the remaining due Symbols are flagged stale without more calls | The interval is measured on our clock, so a provider stamp cannot skew it; a down provider is not hammered once per Symbol (ticket 08 adds the breaker). |
| 2026-11-24 | 06 | Shape of the settings and refresh API, and where stale appears | stale on every read; stale only on refresh responses | Settings body {min_quote_interval_minutes, job_time 'HH:MM'}; refresh responses {symbol_id, latest_price\|null, stale}; Symbol list/detail carry latest_price {price, as_of, source, data_age_seconds} with no stale flag | Staleness is only known at refresh time (provider failure); reads never call the provider. |
| 2026-11-24 | 06 | How do queries read the settings without importing a repository (architecture rule)? | separate reader port; relax the rule | MarketDataSettingsReader port (get) with MarketDataSettingsRepository extending it (save); one SQL class implements both | Query-side code may not import anything named repository. |
| 2026-11-24 | 06 | Quote refresh calls the provider inside the request transaction (review 06-r1 N1) | stepwise scope now\|leftover for ticket 08 | leftover for ticket 08 | ADR 0027 covers backfill only; low impact for one user; ticket 08 reworks provider calls (resilience) and is the natural place |
| 2026-11-24 | 07 | 03-07 needs apscheduler for its scheduler adapter (installs refused, owner parked) | park 07\|build calendar, job runs and UpdateDailyPrices now; move scheduler adapter to parked 13 | build calendar, job runs and UpdateDailyPrices now; move scheduler adapter to parked 13 | Same split as 05; owner asked to continue with ready work |
| 2026-11-24 | 07 | Daily job design: failure semantics, no-bar days, event batching | see choice | A run fails only when every Symbol failed; a failed day stops the catch-up (retried at next start); a weekday with no bar succeeds with 0 updated and publishes no DailyPricesUpdated; the first run fetches per Symbol from last stored day+1 and skips Symbols already current; one outage stops further provider calls (rest failed); per-day events go out via new EventPublisher.publish_all (one outbox statement) so event inserts stay within the N+1 budget; the entry point run_daily_prices(app, provider) re-raises after reporting | Matches the ticket and ADR 0027; publish_all already existed on OutboxEventPublisher, now on the port; scheduler adapter parked in task 13 must catch the re-raise |
| 2026-11-24 | 07 | How does a day already succeeded elsewhere stop a second run? | return bool from add and roll back the day's scope; raise from the repository | JobRunRepository.add returns False (upsert only replaces non-succeeded rows); the use case raises an internal error inside the scope to roll back, logs, and stops the catch-up | No second set of events for one day, without a domain exception for a normal race |
| 2026-11-24 | 14 | At what time does a stored close count as of for the Latest price and its Data age (supersedes decision 18)? | Midnight UTC of its day; 17:30 Europe/Amsterdam session close | 17:30 Europe/Amsterdam on the close's day | Grill Decision 12: as-of is the end of the session. Midnight let a morning quote beat the same day's close and overstated the close's age; GetLatestPrices already clamps age at 0, so the never-negative reason no longer applies. |
| 2026-11-24 | 14 | Where does BackfillPriceHistory get the due-day bound, and how is the cap shared? | Settings reader in BackfillScope plus a TradingCalendar constructor argument; separate cap in each use case | BackfillScope.settings + TradingCalendar argument; shared domain helper price.bars_through(bars, day) | Same bound as the daily job (latest_due_day with the settings job time) with one helper both use. |
| 2026-11-24 | 14 | Which runs publish DailyPricesUpdated? | Only runs with updated Symbols; every succeeded run | Every succeeded trading-day run, symbol_ids possibly empty; failed runs publish none | Contract: one per trading-day run, so the newest day of a catch-up always carries is_latest true (M1-3). |
| 2026-11-24 | 14 | Second review after the 03-14 fix round? | re-review\|skip | skip | Fix is tests only (frozen clock, summer-time case); flaky test passed 20 runs in a row |
| 2026-11-24 | 10 | How does the Symbols page link rows to /symbols/$symbolId and enter from the Dashboard before ticket 11 exists? | placeholder route; skip links; build the screen | Register /symbols/$symbolId with PlaceholderPage (ticket 11 replaces it); Dashboard entry is a static SymbolsTile reporting onHasData(false) | Typed Link needs the route; a query-free tile keeps first-run state and existing dashboard tests intact |
| 2026-11-24 | 10 | Second review after the 03-10 fix round? | re-review\|skip | skip | Fix is formatting, time zone and accessible names exactly as the review specified; each change shown red first |
| 2026-11-24 | 11 | 03-11 needs the echarts dependency (installs refused) | build without chart\|park | park | The chart is the screen's core; owner asked to park blocked work and continue |
| 2026-11-24 | 12 | Add a note that job time takes effect once the daily job is scheduled? | note,no note | no note, just save | D02 lists only the minimum interval for Market data and has no such copy |
| 2026-11-24 | 15 | formatMoney rounding mode | half-even in the frontend\|Intl default, API sends 2 dp | Intl default, API sends 2 dp | ADR 0004 rounds money to 2 dp at the API boundary; the frontend only formats |
| 2026-11-24 | 03 | Dependency installs refused by auto mode | allow installs\|httpx adapter\|park | allow installs | Owner chose option A and allowed uv add and pnpm add in settings.local.json; unparks 03-03, 03-11, 03-13 |
| 2026-11-24 | 03 | vcrpy cannot intercept curl_cffi used by yfinance | disable curl_cffi\|live tests\|other recorder | disable curl_cffi | Set YF_DISABLE_CURL_CFFI=1 (documented yfinance switch) so it uses requests, which vcrpy records |
| 2026-11-24 | 03 | Cassettes depend on yfinance session state and test order | cold session per test\|ordered tests | cold session per test | Reset the yfinance singleton and stub its cookie cache so each cassette stands alone |
| 2026-11-24 | 03 | How to record a provider 500 | edit a cassette\|unknown ticker recording | edit a cassette | Yahoo cannot be made to fail; unknown tickers route through consent pages, so the quote cassette was edited to a 500 |
| 2026-11-24 | 03 | resolve cannot verify the ISIN (Yahoo returns none) | trust caller ISIN\|refuse | trust caller ISIN | Check exchange and currency only; ISIN comes from the caller |
| 2026-11-24 | 03 | Unlisted Yahoo cookie host and ISIN-less search results | A allow fc.yahoo.com, ISIN-only search\|B also allow businessinsider for ISIN lookup\|C direct Yahoo JSON\|D spec change | B | Owner chose B: meets the ticket's name, ticker and ISIN search; accepts a fragile scraper dependency |
| 2026-11-24 | 03 | What does Yahoo search do with a name or ticker result whose ISIN the yfinance lookup (markets.businessinsider.com) cannot give, and how far is the lookup trusted? | A) return the result with an empty or placeholder ISIN; B) drop the result; C) fail the whole search; D) accept whatever ISIN the lookup returns | B, plus a check: the lookup's ISIN counts only if Yahoo's own ISIN search lists the same ticker under it. A transient lookup failure raises ProviderUnavailableError. | A Listing always has an ISIN and AddSymbol re-resolves by ISIN, so an ISIN-less result must not be offered. Probing showed the lookup answers '-' for most UCITS ETFs and wrong ISINs for many European tickers (ENI.MI, INGA.AS, MC.PA, ASML.AS), so unverified answers would add wrong Symbols. Result: name/ticker search works for tickers where the lookup is right (US listings such as AAPL); for most European ETFs the owner searches by ISIN, which returns the listing Yahoo has for it. |
| 2026-11-24 | 03 | Implementer check flags ADR 0010 as an implementer-no-adr-or-manual violation | treat as violation\|accept as orchestrator/doc-writer commit | accept | docs/adr/0010 was edited by a doc-writer and committed by the orchestrator in 00e18fe (owner-approved hosts); the implementer commits bb4e242 and 72a2880 touch no ADR or manual |
| 2026-11-24 | 03 | Is a history range starting after today an error? | empty history\|ProviderError | empty history | yfinance raises 'start date cannot be after end date' client-side for last-stored-day+1 on a day with no new bar; the daily job hits this on ordinary days, and spec Grill Decision 3 skips days without a bar |
| 2026-11-24 | 03 | Correction: why a history range starting after today is an empty history | empty history\|ProviderError | empty history | Corrects the previous entry: the 'start date cannot be after end date' error is returned by Yahoo itself (not raised client-side by yfinance). The choice stands: the daily job's last-stored-day+1 request on a day with no new bar must give no bars, not a failure (spec Grill Decision 3) |
| 2026-11-24 | 03 | Blocking finding R1 left after review round 2 | extra fix round\|park | extra fix round | Owner chose A: the fix is small and clear (test must not call live Yahoo) |
| 2026-11-24 | 03 | Where does the production app get the Yahoo provider? | default inside create_app\|separate create_production_app | separate create_production_app | Tests build create_app directly and keep main's no-provider 503 path, so no test can reach Yahoo by default; app.main uses create_production_app, which also closes 03-13's no-production-provider leftover |
| 2026-11-24 | 03 | Implementer check flags docs after the rebase repair | treat as violation\|accept | accept | Whole-branch scan now includes the doc-writer's rebased commit 08d9b38 and orchestrator commit 41cd0f9; the repair only resolved conflicts in docs/manual/README.md and code-area-map.md, keeping main's text plus the doc-writer's two rows (verified by diff) |
| 2026-11-24 | 04 | Hold M1 behind 04's owner-only ISIN input? | wait \| park 04 and continue | park 04 and continue | Owner asked to proceed unattended; only the owner can paste ISINs; nothing depends on 04 |
| 2026-11-24 | 08 | Which task gets the single free slot: 03-08 or 04-17? | 03-08 \| 04-17 | 03-08 | Spec order 03 before 04; 08->09 is spec 03's longest remaining chain |
| 2026-11-24 | 08 | What counts as one breaker failure and one budget call, and how is ProviderUnavailable published once? | per attempt\|per call after retries | Breaker counts a call that failed all 3 attempts; each attempt (one yfinance round trip) spends 1 budget call; the adapter flags exactly one error per breaker opening and budget day (announce), use cases publish via a ProviderNotices port in its own outbox transaction; search drops unavailable results and raises only if none succeeded | Matches 5 consecutive failures without tripping on one bad call; budget limits real requests; announce state is in memory so a restart may announce once more |
| 2026-11-24 | 08 | Daily request budget: count one call per port method (Grill Decision 2) or every provider round trip including retries? | per port method \| every round trip | every round trip | Errs on the safe side of Yahoo's limits; reviewer recommended keeping it with an ADR; owner asked for recommended options automatically |
| 2026-11-24 | 08 | How to repair 03-08's rebase conflict when the guard denies rebase onto main? | owner rebases \| merge main then reset --soft main and squash \| park | merge main then reset --soft main and squash | Owner approved in the terminal |
| 2026-11-24 | 08 | Does the fake market data provider (04-17) go through Resilience? | wrap fake in Resilience; keep fake a plain provider | keep fake a plain provider | The fake is canned and offline, so retries, breaker and daily budget add nothing; production still wraps Yahoo with notices and budget. |
| 2026-11-24 | 08 | Implementer check flags ADR/manual files after the squash | split docs back out \| accept | accept | The squash folded the doc-writer's already-checked docs (doc-writer check clean at 1211d2d) into one commit; no implementer wrote ADRs or the manual |
| 2026-11-24 | 09 | Link target for a multi-Symbol failed daily run | no link; new symbols link screen | new symbols link screen | Ticket asks for a link to the Symbols page; LinkScreen had only symbol (needs an id) |
| 2026-11-25 | 09 | Git guard refuses subagent commits (cannot determine branch); who commits? | orchestrator commits \| this one only \| owner commits \| fix guard first | orchestrator commits | Owner's standing approval in the terminal (2026-11-24); orchestrator verifies the task branch first, never main |
| 2026-11-25 | 08 | Long outage: announce ProviderUnavailable on every failed half-open trial (every ~15 min) or once per outage? | every re-open \| once per outage (closed->open only) | once per outage (closed->open only) | Avoids notification spam during a long outage; owner asked for recommended options automatically |
| 2026-11-25 | 16 | Pence-quoted listings (GBp, ZAc): map currency only, or also divide prices by 100? | currency only \| also /100 | also /100 | Prices would otherwise be 100x too high |
| 2026-11-25 | 16 | resolve: when the ISIN lookup cannot confirm, refuse or trust the client ISIN? | refuse \| trust | trust | The lookup is unreliable for many European tickers; a confirmed mismatch still raises ListingMismatchError |
| 2026-11-25 | 16 | Subagent used a different commit form (commit -a) after a guard misread | revert \| accept | accept | Same branch-misread the owner approved orchestrator commits for; commit is on the task branch |
| 2026-11-25 | 04 | Which ISINs does the probe use, and may the ADR name them? | owner's holdings \| public examples | public examples, named in the ADR | Owner said specific ISINs are not needed at this point |
| 2026-11-25 | 04 | Is the daily request budget of 500 enough for the ISIN probe and normal ISIN lookups? | Keep 500 \| Raise it | Keep 500 | Probe of 5 ISINs cost 20 provider calls (4 per ISIN: search, listing metadata, history, quote). A name search costs about 1 + 2 per result (max 8 results), about 17 calls. 500 leaves room for dozens of searches plus the daily update. No cassettes committed: the unit test uses an in-test fake provider, which meets the acceptance criterion. |
| 2026-11-25 | 04 | Re-run the M1 milestone review after 03-04 landed? | full re-review \| gate only | gate only | 03-04 is a standalone tool already reviewed clean (04-r1); lean checks |
| 2026-11-25 | 18 | Backfill failure notification date: add a date to the event or use the failure date in the handler? | change PriceUpdateFailed \| failure date in handler | failure date in handler | Keeps the event unchanged and the backfill catch site untouched (03-17 owns it) |
| 2026-11-25 | 17 | 03-17 needed 03-18's enums and conflicted with main | owner rebases \| merge-then-squash | merge-then-squash | Owner's standing approval for conflicts (2026-11-25); merged main twice so the squash keeps 05-04 |
| 2026-11-25 | 17 | B1: carry the refusal reason as UnavailableReason or extend FailureReason? | UnavailableReason \| extend FailureReason | extend FailureReason | Keeps PriceUpdateFailed.reason a single enum type |
| 2026-11-25 | 20 | Review round for a one-line e2e locator fix? | full review \| skip, verified by full gate | skip, verified by full gate | Owner prefers lean post-build checks; one-line test change, make gate with Playwright passed 3/3 in the worktree |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| yfinance curl_cffi disabled in production, not only in tests | marketdata/adapters/outbound/yahoo.py | requests transport may hit Yahoo rate limits more often live; set YF_DISABLE_CURL_CFFI only in tests | 10 |  | ✓ |
| Yahoo tidy follow-ups: test pence /100 on daily_history; daily_history fails on a chart without currency; n29 check could match the DNSError attribute name; resolve refuses on lookup error though decision says trust when unconfirmable; one search can spend up to 41 budget calls with 20 results | backend/src/app/marketdata/adapters/outbound/yahoo.py | 16-r1 N1-N3 N5 N6 | 30 |  |  |
| Price chart: clear the selected range preset after a manual slider zoom (ECharts datazoom) | frontend PriceChart | 03-19 skipped part of n52; not verifiable in jsdom | 10 |  |  |
| Frontend polish follow-ups: test that polling stops; preset aria-pressed after manual zoom; format decimals from strings not Number(); route type rename only; 'required' message persists; unhandled chart preload rejection; formatter cache written twice | frontend/src/features/marketdata, lib/format.ts, notifications | 19-r1 non-blocking | 30 |  |  |
| ISIN probe follow-ups: reuse the MarketDataProvider port; frozen helper classes; fix the --file usage path; name the bad ISIN line; recording mode not built (decision); test per-ISIN call count and error paths | backend/tools/probe_isins.py, backend/tests/tools/test_probe_isins.py | 04-r1 N1-N6 | 30 |  |  |
| Tighten the 50-symbols test: wait for the second list call, then assert exactly 2 list calls and no per-row calls | frontend/src/features/marketdata SymbolsPage tests | 19-r2 note | 10 |  |  |
| Notifications tidy follow-ups: drop REASON_* aliases in backfill_price_history.py; smoother text when the 5-name cap and removed Symbols combine; closed reason enums dead-letter an unknown future code (document or add a fallback) | marketdata backfill_price_history.py, notifications events.py | 18-r1 N3-N5 | 20 |  |  |
| Jobs/backfill tidy remainder: search blank-query rejection and max length, tighter ticker assertion (n3); correlation-ID log test, slim-image ZoneInfo check, >3-day catch-up query-budget test (n10); job_run (status, trading_day) index led by job (migration) and lost-day call logging (n12); failed backfill retried every run; AddSymbol provider call inside the request transaction (n13) | backend/src/app/marketdata/, backend/tests/marketdata/ | 03-17 skipped parts | 60 |  |  |
| Race tests: exercise removal during the provider call via set_during_history; quote refresh's Symbol-exists check runs without the Symbol lock (tiny orphan window); refused budget/breaker calls count as provider calls; 30 s shutdown grace exceeds Docker's 10 s stop timeout; drop the _COMPLETE alias | backend/src/app/marketdata/, backend/tests/marketdata/ | 17-r1 N1-N3 S1 S2 | 40 |  |  |
| Budget and breaker notification texts written out twice in the notifications handler | backend/src/app/notifications/adapters/inbound/events.py | 17-r2 N6 | 5 |  |  |
| PRIORITY: test that every UnavailableReason value is also a FailureReason and every reason has a notification text; FailureReason(error.reason.value) at backfill_price_history.py:40 raises ValueError otherwise, leaving the Symbol backfilling and aborting the daily run | backend/src/app/marketdata/application/commands/backfill_price_history.py:40, tests | Mcleanup N4 | 20 |  |  |
| Docstrings: circuit_open is also returned for a call that was made and failed (errors.py:41, api.py:97); ProviderUnavailable is once per outage, not per opening (api.py:116) | backend/src/app/marketdata/application/errors.py, api.py | Mcleanup N2 N3 | 5 |  |  |

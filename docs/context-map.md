# Context map

The seven bounded contexts, one module each (ADR 0001). Arrows show planned domain events (A6, A7): the publisher writes to its outbox, subscribers react in process. Synchronous calls between modules use only the published application interface. Event names are planned in the specs and may change in their grills. Events need the outbox from spec 02.

```mermaid
flowchart LR
    identity["Identity & Access<br/>identity"]
    marketdata["Market Data<br/>marketdata"]
    portfolio["Portfolio<br/>portfolio"]
    taxation["Taxation<br/>taxation"]
    valuation["Valuation<br/>valuation"]
    withdrawal["Withdrawal Planning<br/>withdrawal"]
    notifications["Notifications<br/>notifications"]

    portfolio -- "TransactionRecorded / Edited / Deleted / Imported" --> taxation
    portfolio -- "TransactionRecorded / Edited / Deleted" --> withdrawal
    marketdata -- "PricesUpdated / DailyPricesUpdated" --> valuation
    valuation -- "ValuationsRecalculated" --> withdrawal
    valuation -- "ValuationSettingsChanged" --> withdrawal
    marketdata -- "PriceUpdateFailed / ProviderUnavailable" --> notifications
    valuation -- "ValuationLabelChanged" --> notifications
    withdrawal -- "PlanRecalculated / PlanMonthStarted" --> notifications
    marketdata -. "EventDeadLettered" .-> notifications
    portfolio -. "EventDeadLettered" .-> notifications
    taxation -. "EventDeadLettered" .-> notifications
    valuation -. "EventDeadLettered" .-> notifications
    withdrawal -. "EventDeadLettered" .-> notifications
    notifications -. "EventDeadLettered (own outbox)" .-> notifications
```

## Contexts

| Context | Module | Owns |
| --- | --- | --- |
| Identity & Access | `identity` | The single account, password, sessions. |
| Market Data | `marketdata` | Symbols, price history, quotes, the market-data provider port and its adapter. |
| Portfolio | `portfolio` | Transactions, broker CSV import, holdings, cost, gains, performance. |
| Taxation | `taxation` | Box 3 estimates and the editable rates per year. |
| Valuation | `valuation` | The four models, analysis periods, sell windows, target prices, valuation score and label, accuracy check. |
| Withdrawal Planning | `withdrawal` | Yearly target, rolling monthly plan, recorded sales, plan history. |
| Notifications | `notifications` | In-app notifications raised by events from the other contexts. |

## Relationships

- **Portfolio to Taxation:** Taxation keeps its own projection of holdings built from Portfolio's transaction events; it never reads the `portfolio` schema.
- **Market Data to Valuation to Withdrawal:** the daily job calls Market Data; the follow-on recalculation of scores and plans runs through events.
- **Everything to Notifications:** Notifications subscribes; other modules raise a notification by publishing an event.
- **Every module to Notifications via `EventDeadLettered`:** when any module's handler fails five times, the dispatcher publishes `events.EventDeadLettered` to that publisher's outbox. `notifications` subscribes to it and raises an `error` Notification naming the publisher module and the event type, with the 8-hex short form of the event ID as reference and no link. `RaiseNotification` is idempotent per source event. `notifications` also subscribes to its own outbox, which is safe because a dead `EventDeadLettered` does not loop. The edge is drawn dotted in the diagram.
- **Platform to Notifications (unhandled errors):** the platform's error reporter (`app/platform/errors.py`) calls `NotificationsApi.report_unhandled_error` through the published interface, in a fresh transaction, when an API request or a background job hits an unhandled exception. No event is published. Notifications raises an `unexpected_error` Notification, or counts an occurrence on the newest one with the same fingerprint when it is under an hour old. The reporter never raises. See ADR 0025.
- **Synchronous reads (published interfaces):** Market Data asks Portfolio whether a Symbol is in use before removing it; Valuation and Portfolio read prices from Market Data (Portfolio's holdings query calls `MarketdataApi.latest_prices` through its `LatestPrices` port, one batch call, and `symbol_summaries` for names); Withdrawal reads holdings from Portfolio and labels and targets from Valuation, and records a sale through Portfolio's published command.
- **Shared Symbol lock:** `RecordTransaction` and `EditTransaction` (Portfolio) and `RemoveSymbol` (Market Data) each take the `SymbolLock` port (`app/ports/symbol_lock.py`; adapter `app/platform/symbol_lock.py`, a transaction-scoped Postgres advisory lock keyed on the Symbol ID) before they check the Symbol. This closes the race where a Symbol is removed while a Transaction is recorded for it, without either module importing the other. The ledger version check still decides races on the same ledger. The advisory key range is shared with Notifications' fingerprint lock. See ADR 0032.
- **Event tables per module:** each publishing or subscribing module owns its `outbox`, `outbox_delivery` and `inbox` tables in its own schema (ADR 0005). A module gets them by calling `create_event_tables(schema)` (from `app.platform.events.migration`) in its own Alembic revision, and `drop_event_tables` on downgrade; the module template is unchanged. `notifications` has them from revision `0002`. A module that publishes without these tables fails at its first publish. See ADR 0022.
- **Event delivery:** one in-process dispatcher reads each publisher's outbox and delivers to subscribers' handlers at least once, with an inbox in the subscriber's schema for idempotency. A handler that fails five times is a Dead letter and the publisher's outbox gains `events.EventDeadLettered`. A module is read by the dispatcher once it is listed in `collected_event_publishers()` and its subscriptions in `collected_event_subscriptions()` (`app_factory`). See ADR 0022.
- **Identity** publishes no events and no module subscribes to it. It owns the `identity.account` table (at most one row, enforced in the database), the `identity.session` table (token hash, account ID, timestamps; no foreign key to `account`) and the Argon2id password hashing; no other module reads any of them.
- **Market Data** is an anti-corruption layer over the external provider (A13). It publishes `marketdata.SymbolAdded` (symbol ID, ISIN, exchange, ticker) and `marketdata.SymbolRemoved` (symbol ID) through its own outbox (`marketdata.outbox`, migration `0002`), in the same transaction as the change. Payloads hold IDs and listing codes only. It also publishes `marketdata.PricesUpdated` (symbol ID, last price date; the trading day is empty for a backfill) when a Backfill completes, and `marketdata.PriceUpdateFailed` (scope `backfill`, symbol IDs, reason code) when it fails, through the same outbox and in the transaction of the last write (ADR 0027). Prices live in `marketdata.price_daily` (migration `0003`). Market Data subscribes to its own `marketdata.SymbolAdded` (subscription `marketdata.backfill_on_symbol_added`) and queues a one-off Backfill for the new Symbol; no other module subscribes. Its published interface `MarketdataApi` (`app.marketdata.application.api`) offers `symbol_summaries(symbol_ids)` (one query; unknown IDs are absent), `added_symbol_ids()` (one query), `adjusted_close_series(symbol_id, period)` (one query; sorted by day) and `adjusted_close_series_batch(symbol_ids, period)` (one query for all Symbols; a Symbol with no rows maps to an empty series), and `latest_prices(symbol_ids)` (one query for all Symbols, joining the stored quote and the last close; the newer of the two, a close counting as of 17:30 Europe/Amsterdam on its day; a Symbol with no price is absent), returning `SymbolSummary`, `PriceSeries` and `LatestPrice` values. The daily price job (task 07; scheduled by the in-process `MarketDataScheduler` at the settings `job_time` and once at startup, task 13, ADR 0030) publishes `marketdata.PricesUpdated` with `trading_day` set for each Symbol updated, one `marketdata.DailyPricesUpdated` per succeeded trading-day run (trading day, symbol IDs, possibly empty, `is_latest` true only for the newest day of a catch-up, job run ID) and `marketdata.PriceUpdateFailed` with scope `job_run` when Symbols failed, all in the day's transaction through `publish_all` (ADR 0028). Its runs live in `marketdata.job_run` (migration `0005`; unique job and trading day). Quotes live in `marketdata.quote` and the Market data settings in `marketdata.market_data_settings` (migration `0004`); no event is published for either.
- **Portfolio** (`app/portfolio`, spec 04 tickets 01-02): one `SymbolLedger` aggregate per Symbol and one `AccountLedger` for fees without a Symbol, each referencing a Symbol by ID only; a `Holding` is derived from a ledger. Tables live in the `portfolio` schema (migration `0002`: ledger, transaction, and the event tables from `create_event_tables`). It publishes `portfolio.TransactionRecorded` through its own outbox, in the transaction that saves the ledger; the payload is a `TransactionSnapshot` (transaction ID, type, symbol ID or none, trade date, quantity, price, amount, fees, source; all amounts EUR). It also publishes `portfolio.TransactionEdited` (the `before` and `after` snapshots) and `portfolio.TransactionDeleted` (the deleted `transaction` snapshot) the same way (ticket 03). No module subscribes yet, so the Taxation and Withdrawal edges are still planned; Imported events come in later tickets. Portfolio reads Symbols from Market Data synchronously through `MarketdataApi.symbol_summaries` (via its `SymbolCatalog` port) to check a Symbol is tracked. Market Data reads Portfolio synchronously the other way: `RemoveSymbol` asks `PortfolioApi.symbol_in_use` through its `SymbolUsage` port and refuses removal with 409 while the Symbol has transactions. `PortfolioApi` is implemented by `SqlPortfolioApi` (on `app.state`) and has four methods (ticket 07): `holdings()` returns the `HoldingsView` that `GET /holdings` serves (planned consumer: the withdrawal plan, spec 10, which reads holdings); `record_sell(RecordSell)` records a manual sell and returns a `TransactionRecordedResult`, with the same validation and the same `TransactionRecorded` event as a manual sell through HTTP (planned consumer: the withdrawal plan, spec 10, recording a sale); `symbol_in_use(symbol_id)` is Market Data's removal guard (in use today); `cash_flows(period)` returns signed `CashFlow` rows for an inclusive `DateRange` or all dates, sorted by trade date (buy -(gross + fees), sell +(gross - fees), dividend +amount, fee -amount; planned consumers: performance, spec 06, and Box 3 tax, spec 07). `PortfolioApi` also publishes `DuplicateTransactionError` (from `app.portfolio.application.api`): the ledger repository raises it when a save breaks the unique index on a transaction's source and external reference, so a caller such as the broker import (spec 05) can skip or report the duplicate instead of seeing a raw database error. See ADR 0029 and ADR 0032.

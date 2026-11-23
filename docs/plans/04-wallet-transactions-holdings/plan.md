# Plan: 04 Wallet: transactions and holdings

**Spec:** [docs/specs/04-wallet-transactions-holdings.md](../../specs/04-wallet-transactions-holdings.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

Built on specs 01 (session-protected `/api/v1`, shell, Dashboard tile grid), 02 (`EventPublisher`, per-module outbox) and 03 (`MarketdataApi`, `DataAgeBadge`, the `/symbols` page, `RemoveSymbol`). Design: D05 (Wallet) and D02 (Dashboard portfolio-value tile).

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Backend: ledger maths, transaction commands with events, transactions list, holdings, removal guard, published interface | 1850 |
| M2 | Wallet screen (holdings, transactions, add/edit sheet) and the Dashboard portfolio-value tile | 1230 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | ledger-domain | Transaction types, `SymbolLedger` and `AccountLedger`, average cost and gains (pure domain) | — | complex | | | 350 | M1 |
| 02 | record-transaction | Transaction table, ledger repository, `RecordTransaction`, `POST /transactions`, outbox event | 01 | standard | | ✓ | 380 | M1 |
| 03 | edit-delete-transaction | `EditTransaction` and `DeleteTransaction` with whole-sequence validation and events | 02 | standard | | | 250 | M1 |
| 04 | transactions-list | Filtered, cursor-paginated transactions list | 02 | standard | | | 200 | M1 |
| 05 | holdings-query | Holdings per Symbol and totals at the latest prices, with data age | 02 | complex | | | 350 | M1 |
| 06 | symbol-removal-guard | "Symbol in use?" query and `marketdata`'s removal guard | 02 | standard | | | 120 | M1 |
| 07 | portfolio-published-api | `PortfolioApi`: `holdings`, `record_sell`, `symbol_in_use`, `cash_flows` | 05, 06 | standard | | | 200 | M1 |
| 08 | wallet-holdings-ui | Wallet screen with the holdings table and totals | 05 | standard | ✓ | | 350 | M2 |
| 09 | transactions-ui | Transactions list with filters, pagination and delete confirmation | 04, 03, 08 | standard | ✓ | | 300 | M2 |
| 10 | transaction-form | Add/edit transaction sheet (`TransactionFormSheet`) and the amount preview endpoint | 02, 03, 09 | standard | ✓ | | 400 | M2 |
| 11 | dashboard-value-tile | Dashboard portfolio-value tile | 05, 08 | standard | ✓ | | 180 | M2 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

01 and 05 are `complex` because they hold the money maths (average cost, gains, totals). Only 02 changes the schema. The four UI tasks run one at a time (W9).

## Shared contract for tickets 01–11

Binding names; tickets use them exactly.

### Domain (`app.portfolio.domain`, pure)

| Name | Kind | Notes |
| --- | --- | --- |
| `Transaction` | entity | `transaction_id`, `type` (`TransactionType`: `buy`, `sell`, `fee`, `dividend`), `trade_date`, `symbol_id: SymbolId \| None`, `quantity: Decimal \| None`, `price: Money \| None`, `amount: Money`, `fees: Money`, `source` (`TransactionSource`: `degiro_import`, `ibkr_import`, `manual`), `external_reference: str \| None`. Construction validates fields per type (buy/sell: Symbol, quantity > 0, price > 0, fees ≥ 0, amount = quantity × price rounded to the cent; dividend: Symbol, amount > 0; fee: optional Symbol, amount > 0); every Money is EUR. |
| `SymbolLedger` | aggregate | One Symbol's transactions and version. `record(tx)`, `replace(tx_id, tx)`, `remove(tx_id)`; each replays the dated sequence (Grill Decision 7 order) and raises `NegativeHoldingError` (date, held, requested) if shares go below zero at any date. |
| `AccountLedger` | aggregate | Fees without a Symbol; same commands; no holding invariant. |
| `Holding` | value object | `symbol_id`, `shares`, `average_cost`, `cost_basis`, `realized_gain`, `dividends`, `fees_paid`, from `SymbolLedger.holding()` (unrounded). |
| `HoldingValuation` | domain service | `value(holdings, prices) -> HoldingsView`: current value, unrealized € and %, totals (account fees included in totals' fees paid), `incomplete` when a held Symbol has no price; rounds at the end (ADR 0004). |

### Application (`app.portfolio.application`)

| Name | Kind | Notes |
| --- | --- | --- |
| `LedgerRepository` | outbound port | `get(symbol_id \| None) -> SymbolLedger \| AccountLedger`, `save(ledger)` with optimistic version check → `ConcurrentChangeError`. |
| `TransactionReadModel` | outbound port | `list(filters, page) -> CursorPage[TransactionRow]`, `all_ledger_rows() -> ...` for holdings in one query, `exists_for_symbol(symbol_id)`, `cash_flows(period)`. |
| `LatestPrices` | outbound port | `latest(symbol_ids) -> Mapping[SymbolId, LatestPrice]`; adapter calls `MarketdataApi.latest_prices`. |
| `SymbolCatalog` | outbound port | `summaries(symbol_ids) -> Mapping[SymbolId, SymbolSummary]`; adapter calls `MarketdataApi.symbol_summaries`. |
| `RecordTransaction`, `EditTransaction`, `DeleteTransaction`, `PreviewTransaction`, `ListTransactions`, `GetHoldings`, `GetHolding`, `SymbolInUse`, `ListCashFlows` | use cases | Inbound ports. |

### Published interface (`app.portfolio.application.api.PortfolioApi`, async)

| Method | Result | Ticket |
| --- | --- | --- |
| `holdings() -> HoldingsView` | `HoldingsView(rows: Sequence[HoldingRow], totals: HoldingsTotals, prices_as_of: datetime \| None, incomplete: bool)`; `HoldingRow` has `symbol_id`, `name`, `isin`, `shares`, `average_cost`, `cost_basis`, `current_value`, `unrealized_gain`, `unrealized_gain_pct`, `realized_gain`, `dividends`, `fees_paid`, `price_as_of`, `data_age` | 05 (use case), 07 (published) |
| `record_sell(command: RecordSell) -> TransactionRecordedResult` | `RecordSell(symbol_id, trade_date, quantity, price, fees)`; result `transaction_id`; `NegativeHoldingError` as for the API | 07 |
| `symbol_in_use(symbol_id: SymbolId) -> bool` | True when any transaction references the Symbol | 06 |
| `cash_flows(period: DateRange \| None) -> Sequence[CashFlow]` | `CashFlow(transaction_id, trade_date, type, symbol_id, quantity, gross_amount, fees, net_amount)`; `net_amount` signed: buy −(gross + fees), sell +(gross − fees), dividend +amount, fee −amount; sorted by date | 07 |

### Events (`portfolio` outbox, same transaction as the change)

| Event | Payload | Ticket |
| --- | --- | --- |
| `TransactionRecorded` | `transaction` snapshot (`TransactionSnapshot`: ID, type, Symbol, trade date, quantity, price, amount, fees, source) | 02 |
| `TransactionEdited` | `before`, `after` snapshots | 03 |
| `TransactionDeleted` | `transaction` snapshot | 03 |

### Schema (`portfolio`, one additive migration in ticket 02)

`ledger` (key: `symbol_id`, nullable for the account ledger via a sentinel key; `version`), `transaction` (indexes on (`symbol_id`, `trade_date`) and (`trade_date`); unique partial index on (`source`, `external_reference`) where the reference is set; `NUMERIC` money 2 dp, price 4 dp, quantity 6 dp), the module's `outbox` (02's helper from `app.platform.events`).

### REST (`/api/v1`, session required, problem details)

| Endpoint | Ticket |
| --- | --- |
| `POST /transactions` | 02 |
| `PUT /transactions/{id}`, `DELETE /transactions/{id}` | 03 |
| `GET /transactions?symbol=&type=&source=&from=&to=&cursor=&limit=` | 04 |
| `GET /holdings`, `GET /holdings/{symbolId}` | 05 |
| `POST /transactions/preview` | 10 |

A sell or edit that breaks a holding is a 422 problem with type `negative-holding` and the held and requested quantities; a lost race is 409.

### Frontend

`frontend/src/features/portfolio/`: the Wallet route `/wallet` replaces 01's placeholder (ticket 08), `HoldingsTable` (08), `TransactionsTable` (09), `TransactionFormSheet` (10, props `mode`, `lockedType`, `initialValues`, `onSaved`, and an optional `onSubmit` override that replaces the default `POST /transactions` call), `PortfolioValueTile` (11).

## Contracts with other specs

**Consumed from 01:** session-protected router and every-endpoint test, the authenticated layout, the Wallet placeholder route, the Dashboard tile grid.

**Consumed from 02:** `DomainEvent` and `EventPublisher` from `app/ports/events.py`, and the outbox-table helper from `app.platform.events` (ticket 02 creates `portfolio`'s outbox with it in its own migration).

**Consumed from 03:** `MarketdataApi.latest_prices` (through `LatestPrices`), `MarketdataApi.symbol_summaries` (through `SymbolCatalog`), `GET /symbols` for the Symbol picker, `DataAgeBadge`, the `/symbols` and `/symbols/$symbolId` routes (holdings rows link there; the Wallet links to `/symbols`), and `RemoveSymbol` plus its `SymbolUsage` port slot, which ticket 06 fills.

**Published for later specs:**

- `PortfolioApi.holdings`, `PortfolioApi.record_sell`, `PortfolioApi.symbol_in_use`, `PortfolioApi.cash_flows` (table above). Users: 03 (`symbol_in_use`), 06 (net invested = −Σ `net_amount` over buys and sells, and holdings history from `cash_flows`), 10 (holdings, `record_sell`, withdrawn = Σ `net_amount` of sells this year, plus dividends when the toggle is on), 11 (sells per year with quantity and proceeds from `cash_flows`).
- Events `TransactionRecorded`, `TransactionEdited`, `TransactionDeleted` with full snapshots (07's per-day shares projection; 10's recalculation; 05 adds `TransactionsImported`).
- `RecordTransaction` as the one write path, with `source` and `external_reference` for 05's import and its unique partial index.
- UI: `TransactionFormSheet` with `lockedType="sell"`, `initialValues` (Symbol, quantity, price) and an `onSubmit` override (10 submits through its own record-sale endpoint) for 10's record-sale sheet; `HoldingsTable` and the Wallet route with D05's slots for 06's performance chart and 07's Box 3 link; `PortfolioValueTile` on the Dashboard.

## Coverage of the spec's acceptance criteria

| Acceptance criterion | Tickets |
| --- | --- |
| Buy, sell, fee and dividend added, edited and deleted by hand, type-specific fields, source | 01, 02, 03, 10 |
| No command leaves any Symbol's holding negative at any date | 01, 02, 03 |
| Holdings per Symbol and totals with data age | 05, 08 |
| Money decimal and exact to the cent; worked examples match | 01, 05 |
| Property tests: never negative, gains add up | 01 |
| Transaction events through the outbox | 02, 03 |
| Wallet screen and Dashboard tile work; Wallet usable in under 1 s | 08, 09, 10, 11 |
| A Symbol with transactions can't be removed | 06 |
| Glossary Transaction, Holding, Average cost, Cost basis, Realized gain, Unrealized gain; ADR for the aggregate choice | 01, 05 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | Where does the holdings maths live? | In the query adapter (SQL); in the domain | Pure domain (`SymbolLedger.holding()` + `HoldingValuation`), fed by one read of all ledger rows | A11: totals computed in the domain; the worked examples and properties test it without I/O; one query keeps P2. |
| 2026-11-23 | plan | Who builds the amount preview endpoint? | Backend ticket 02; the form ticket | Ticket 10 | It exists only for the form (D05); keeps 02 focused on the write path. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |

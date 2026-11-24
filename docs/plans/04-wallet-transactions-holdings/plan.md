# Plan: 04 Wallet: transactions and holdings

**Spec:** [docs/specs/04-wallet-transactions-holdings.md](../../specs/04-wallet-transactions-holdings.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

Built on specs 01 (session-protected `/api/v1`, shell, Dashboard tile grid), 02 (`EventPublisher`, per-module outbox) and 03 (`MarketdataApi`, `DataAgeBadge`, the `/symbols` page, `RemoveSymbol`). Design: D05 (Wallet) and D02 (Dashboard portfolio-value tile).

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Backend: ledger maths, transaction commands with events, transactions list, holdings, removal guard, published interface | 1850 |
| M2 | Wallet screen (holdings, transactions, add/edit sheet) and the Dashboard portfolio-value tile | 1230 |
| cleanup | Run-time tasks added during the build | 0 |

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
| 12 | domain-problem-shape | Domain refusals as typed 422 problems | — | standard |  |  | 40 | M2 |
| 13 | stale-warning | M2 fix-forward: stale price warning | — | standard | ✓ |  | 40 | M2 |
| 14 | portfolio-backend-tidy | Portfolio backend tidy-up | — | standard |  |  | 100 | cleanup |
| 15 | import-readiness | Import readiness: duplicates and the removal race | 14 | standard |  |  | 80 | cleanup |
| 16 | wallet-frontend-polish | Wallet frontend polish | 14 | standard | ✓ |  | 120 | cleanup |
| 17 | wallet-e2e | Wallet e2e journey | 16 | standard | ✓ |  | 80 | cleanup |
| 18 | preview-edit-refusal | Preview of an edit gives the edit's refusal | — | standard |  |  | 30 | cleanup |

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
| 2026-11-24 | 01 | Start spec 04 while spec 03 has parked tasks (dependency installs refused)? | wait for 03 to close\|start 04, keep 03 open | start 04, keep 03 open | Owner asked to continue with the next ready spec; 04 uses only 03's landed published interface (symbol_summaries, latest_prices); closing 03 would abandon held tasks |
| 2026-11-24 | 01 | Which domain errors besides NegativeHoldingError does the ledger raise? | Reuse InvalidValueError; add InvalidTransactionError and UnknownTransactionError | InvalidTransactionError (subclass of InvalidValueError) for per-type field rules and ledger mismatches; UnknownTransactionError (DomainError) for replace/remove of an ID not in the ledger | The plan names only NegativeHoldingError; adapters in 02/03 need distinct errors for 422 vs 404. No new glossary term: both are named after the glossary-bound Transaction (doc-writer adds Transaction). |
| 2026-11-24 | 01 | May a dividend or a fee carry separate fees, and may a manual transaction carry an external reference? | Allow; reject | Reject: dividend and fee must have fees = 0; manual source must have no external reference; an import reference must not be blank | GD 6 says amount only for dividends; GD 10's cash_flows net_amount ignores fees for dividend/fee; GD 15 says manual entries have no external reference. |
| 2026-11-24 | 01 | How do replace and the ledger version behave? | replace may change type/ID; version bumped in domain; or not | replace keeps the transaction's ID and type (and Symbol via the ledger), keeps its recording position; version is the loaded version, read-only in the domain (the repository bumps it on save) | GD 8 (edits keep type and Symbol); GD 17 puts the optimistic check in the repository (plan: LedgerRepository.save). |
| 2026-11-24 | 01 | Glossary terms Transaction, Holding, Average cost, Cost basis, Realized gain, Fees paid, Ledger are missing from docs/GLOSSARY.md; add them first? | Implementer adds them; use the plan's binding names and let the doc-writer add them | Use the plan's shared-contract names (Transaction, SymbolLedger, AccountLedger, Holding, average_cost, cost_basis, realized_gain, fees_paid); doc-writer adds the glossary rows | The ticket assigns the glossary rows to the doc-writer and the implementer is told not to edit the glossary. |
| 2026-11-24 | 01 | Second review after the 04-01 test-only fix round? | re-review\|skip | skip | Tests only, as the review asked; N1 test shown failing without the reset branch |
| 2026-11-24 | 02 | How is a ledger keyed and loaded in one query? | ledger_key on transaction + outer join to ledger; two queries; symbol_id IS NULL match | transaction.ledger_key (Symbol ID, or nil UUID for the account ledger) and one LEFT JOIN ledger query ordered by an identity recorded_seq | One query whatever the size; recorded_seq keeps recording order for replay tie-breaks; no cross-schema join. |
| 2026-11-24 | 02 | How does the API reject non-EUR amounts? | optional currency field Literal EUR; no field and fixed EUR | Request bodies carry currency: Literal['EUR'] = 'EUR'; other values give a 422 | The ticket requires non-EUR to be a 422; a typed field keeps validation at the inbound adapter and the intent visible in OpenAPI. |
| 2026-11-24 | 02 | How does the repository save edits and deletes (ticket 03) and how is the race detected? | snapshot diff on load; delete-and-reinsert all rows | Repository keeps the loaded rows per ledger (reads them if absent), inserts new, updates changed, deletes removed; version row inserted ON CONFLICT DO NOTHING on first save or updated WHERE version = loaded, zero rows means ConcurrentChangeError | Keeps recorded_seq stable, handles first-save races, and gives 03 a ready save. |
| 2026-11-24 | 02 | Where does portfolio get a MarketdataApi? | app.state.marketdata_api built in create_app; import marketdata adapter in portfolio | create_app builds SqlMarketdataApi once on app.state; portfolio's catalog adapter takes the MarketdataApi protocol | import-linter allows only application.api across modules; platform composes. |
| 2026-11-24 | 04 | Shape of TransactionReadModel.list: plan says list(filters, page) -> CursorPage | port takes a Page and returns CursorPage; port takes decoded cursor and limit+1 and returns rows, use case builds the page | list(filters, after, limit) -> list[TransactionRow], use case decodes/encodes the cursor and fills Symbol names | Same shape as notifications' reader; keeps cursor encoding out of the SQL adapter and lets the use case do the one batched SymbolCatalog call |
| 2026-11-24 | 03 | How does an edit or delete find the ledger holding a transaction ID? | add LedgerRepository.find_by_transaction; denormalise symbol into the URL | find_by_transaction: one lookup of ledger_key, then the usual single-query ledger load | Keeps the URL /transactions/{id} per the ticket; one command still changes one aggregate, with the same version check |
| 2026-11-24 | 03 | Where is a changed type or Symbol on edit refused? | domain only; use case pre-check | use case raises InvalidTransactionError (422) saying delete and add instead, before building the new Transaction | Domain replace only knows the type; a changed Symbol would otherwise surface as an unclear does-not-fit message |
| 2026-11-24 | 04 | Accept the read-port shape list(filters, after, limit) instead of the plan's list(filters, page) -> CursorPage? | accept\|follow the plan | accept | CursorPage lives in app.platform, which application may not import; later tickets only add methods; reviewer confirmed nothing breaks |
| 2026-11-24 | 04 | Second review after the 04-04 test-only fix round? | re-review\|skip | skip | Tests only, as the review asked; both new tests shown failing under a per-Symbol mutation |
| 2026-11-24 | 03 | Second review after the 04-03 fix round? | re-review\|skip | skip | Small fix exactly as the review specified (next with default, detail assertion); new test shown red first |
| 2026-11-24 | 03 | Implementer role check after repair rebase flags replayed doc-writer commit | violation\|accept | accept | Docs come from the doc-writer commit replayed by the rebase; the repair commit only regenerates the client |
| 2026-11-24 | 05 | How does HoldingValuation take prices without importing marketdata into the pure domain? | domain LatestPrice(price, as_of); pass marketdata's LatestPrice | portfolio domain value LatestPrice(price: Money, as_of); the use case maps marketdata's LatestPrice to it and keeps data_age per row in the application | The domain imports no other module; data age is a Clock-derived display figure, not valuation maths |
| 2026-11-24 | 05 | What do the totals' current value, unrealized gain and % cover when a held Symbol has no price? | sum the priced rows and flag incomplete; null totals | current value and unrealized gain sum the rows that have a value; the total % is over those rows' cost basis; the cost basis total covers every row; incomplete=true | GD 11 asks for totals marked incomplete, not missing; a % over the full basis would mix priced and unpriced positions |
| 2026-11-24 | 05 | Value of a closed position (zero shares), and does its price count towards prices_as_of? | zero value always; null without a price | Zero value and zero unrealized gain with or without a price, % empty (zero basis), never makes the totals incomplete; only held Symbols (shares > 0) date prices_as_of | Ticket: closed positions show realized gain and zero value; GD 11 says the oldest as-of among held Symbols |
| 2026-11-24 | 05 | Read port shape for holdings, and what does GET /holdings/{symbolId} answer for a Symbol without transactions? | all_ledger_rows only; add ledger_rows(symbol_id); 404 or empty holding | TransactionReadModel.all_ledger_rows() and ledger_rows(symbol_id), both one query in recording order returning TransactionRow; the use case rebuilds Transactions and replays them with SymbolLedger/AccountLedger. No transactions for the Symbol -> HoldingNotFoundError -> 404 | No repository on the query side; recording order is the replay's last tie-break; a Symbol without transactions has no Holding |
| 2026-11-24 | 05 | Is GET /holdings cursor-paginated, and in what order are rows? | paginate; one response with totals | One response (rows, totals, prices_as_of, incomplete), rows by Symbol name then ID; percentages 2 dp half-even; data age as data_age_seconds like marketdata | Totals need every row and the row count is bounded by the tracked Symbols; matches DataAgeBadge's input |
| 2026-11-24 | 05 | Where is the holdings router mounted? | add routes to the /transactions router; separate router in app_factory | New portfolio adapters/inbound/holdings_http.py router (prefix /holdings), included in api_v1 in app_factory | Keeps http.py (also touched by ticket 03) free of conflicts; inherits require_session |
| 2026-11-24 | 06 | How does marketdata reach portfolio, and what does the guard check? | SymbolUsage port + adapter over PortfolioApi.symbol_in_use; or marketdata querying portfolio tables | Port SymbolUsage with PortfolioSymbolUsage adapter; SqlPortfolioApi (fresh transaction per call) on app.state.portfolio_api; guard runs before delete, so unknown Symbol still 404 | Only application.api crosses modules; no cross-schema query; mirrors marketdata_api composition |
| 2026-11-24 | 05 | Second review after the 04-05 fix round? | re-review\|skip | skip | One-line filter fix plus a guard, exactly as the review specified; new test shown red (500 IndexError) first; glossary blocker goes to the doc step |
| 2026-11-24 | 05 | Conflict markers committed to main in docs/manual (04-03 repair rebase) | separate fix task\|resolve in 04-05's docs commit | resolve in 04-05's docs commit | 04-05's doc-writer already resolved both files keeping both sides; lands next |
| 2026-11-24 | 06 | Implementer role check after repair rebase flags replayed doc-writer commit | violation\|accept | accept | The context-map change is the doc-writer's replayed commit; the repair only merged app_factory imports and that bullet |
| 2026-11-24 | 07 | Where does cash-flow sign maths live, and what does the read port return? | adapter computes CashFlow in SQL\|read port returns TransactionRow, ListCashFlows signs them | read port returns TransactionRow (list), ListCashFlows computes net_amount | Maths stays in the application layer and is unit-testable with fakes; one query; matches the accepted lists deviation |
| 2026-11-24 | 07 | How does SqlPortfolioApi get what record_sell and holdings need? | reuse the session factory only\|inject marketdata api, clock, ids and dispatcher wake | constructor takes session_factory, marketdata, clock, ids, optional on_commit; app_factory builds it after the dispatcher | RecordTransaction needs the catalog, outbox publisher, clock and ids; holdings needs prices and names via MarketdataApi |
| 2026-11-24 | 07 | Reviewer role check flags docs/ changes in 04-07 | violation\|accept | accept | The docs changes are the doc-writer's, run in parallel with the review by the orchestrator; the reviewer reported no edits |
| 2026-11-24 | 07 | Second review after the 04-07 fix round? | re-review\|skip | skip | Fix is re-exports plus test imports exactly as the review specified; import-linter and make check pass |
| 2026-11-24 | 06 | SymbolReferences port and find_by_transaction are not in the plan's port table | record as deviations\|rename to the plan | record as deviations | Both are small read helpers the plan did not foresee; reviewers judged them sound |
| 2026-11-24 | 12 | Shape of 422 for domain refusals on POST/PUT/DELETE /transactions | ValidationProblem with errors[].loc; add ProblemDetails to the 422 union | ValidationProblem; loc is [body, <field>] where InvalidTransactionError names one (quantity, price, amount, fees, symbol_id), else [body]; type invalid_transaction | The form reads errors[].loc to attach messages to fields; the declared union already holds ValidationProblem so openapi.json and the TS client are unchanged. negative-holding untouched. |
| 2026-11-24 | 08 | The ticket names @tanstack/react-table but it is not installed and a new dependency is a hard stop. How to build HoldingsTable? | plain semantic table\|add @tanstack/react-table (hard stop) | plain semantic table | Fixed columns, no sorting or filtering needed; same pattern as SymbolsTable; avoids a new dependency. Can switch later if sorting is added. |
| 2026-11-24 | 12 | Docs step for 04-12? | run\|skip | skip | Backend error-shape plumbing with no user-visible change until the form (ticket 10) uses it; manual note logged as a leftover for ticket 10 |
| 2026-11-24 | 09 | Table library and dialog primitive for the Transactions list | add @tanstack/react-table and a Radix dialog\|plain semantic table and an inline alertdialog | plain semantic table and an inline role=alertdialog | No new dependency (hard stop); matches HoldingsTable and the SymbolsTable inline confirm. Sorting and column features are not required. |
| 2026-11-24 | 10 | Oversell sentence wording | D05 text exactly; with the trade date as in the delete dialog | D05 text: You hold 40 shares; you can't sell 55. | Ticket and D05 give this sentence; held/requested come from the structured fields via formatShares |
| 2026-11-24 | 10 | Amount preview for buy/sell, and the backend preview endpoint | build backend preview and show amount; leave amount out of the form | Leave the read-only amount out | Orchestrator scoped this task to the frontend over the API on main; no preview endpoint exists and the frontend may not compute the amount; the saved amount shows in the list |
| 2026-11-24 | 10 | Ticket 10's amount preview (POST /transactions/preview) was skipped | leftover\|build it now | build it now | It is an acceptance criterion of ticket 10; the orchestrator's brief did not forbid a new endpoint |
| 2026-11-24 | 10 | Preview an edit with ?transaction_id= (replace instead of add) | add only\|replace mode | replace mode | Previewing an edited sell as a new sale would count it twice and report a false oversell; reviewer agreed |
| 2026-11-24 | 10 | Second review after the 04-10 fix round? | re-review\|skip | skip | Focus handling and fixture corrections exactly as the review specified; four new focus tests shown red first |
| 2026-11-24 | 11 | Where does the Dashboard's quote refresh live, and how is it shared with the Wallet? | hook in the tile; call in DashboardPage; duplicate | Shared hook useRefreshQuotesOnOpen used by WalletPage and PortfolioValueTile | One call site definition (ticket: not duplicated); tile mounts when the Dashboard opens |
| 2026-11-24 | 11 | Empty state and stale flag for the value tile | rows empty vs transactions query; compute stale in UI | Empty when holdings rows are empty; DataAgeBadge stale=false, age shown from API | Holdings carries no stale flag and the UI must not compute one; no extra request |
| 2026-11-24 | 13 | Where does the stale flag come from? | client selection of refresh answer vs server-side flag on GET /holdings | Client selects the refresh answer's per-Symbol stale flags for held Symbols (anyHeldStale), no computation | API already sends the flag; no backend or codegen change |
| 2026-11-24 | 13 | Signed money format | '+€ 900,00' vs Intl's '€ +900,00' | Use Intl nl-NL signDisplay exceptZero output '€ +900,00'; unrealized gains only (AC), realized unchanged | Locale-correct, formatting only |
| 2026-11-24 | 14 | Keep the extra price field on the holding row (beyond the shared contract), or drop it? | keep price on HoldingRow and the API\|drop it and let the client read the price from marketdata | keep price on HoldingRow and the API | The Wallet shows the Latest price used for the current value next to its as-of and data age; one call serves a consistent row and the frontend holds no logic or second lookup. It is rounded to 4 dp through round_price, so it adds no new rounding rule. |
| 2026-11-24 | 14 | Reviewer role check flags docs/ changes in 04-14 | violation\|accept | accept | The docs changes are the doc-writer's, run in parallel with the review; the reviewer reported no edits |
| 2026-11-24 | 16 | Stale badge when the quote refresh request fails, and where the first-run links live | stale / not stale / hide badge; links in tile / on dashboard card only | Not stale (keep the age and as-of from holdings); Import/Add links only on the Dashboard first-run card, the tile says 'No holdings yet.'; previous-page stack in a 'prev' URL search param | A failed refresh proves nothing about staleness, and the age is still shown honestly; one set of links avoids duplicates; URL state survives reload |
| 2026-11-24 | 17 | No offline market data provider exists for the gate stack; how does the e2e add a Symbol? | route-mock API\|seed DB\|MARKET_DATA_PROVIDER=fake setting with canned provider | MARKET_DATA_PROVIDER=fake setting (default yahoo), compose passthrough, journey skips unless set | Portfolio needs a real Symbol; scripts/gate.sh is not editable, but compose interpolates the caller's shell env, so MARKET_DATA_PROVIDER=fake make gate works |
| 2026-11-24 | 17 | Doc-writer edited .env.example (role doc-writer-docs-only); orchestrator chain landed it before acting on the check | revert in a fix task \| accept | accept | One harmless line (MARKET_DATA_PROVIDER=yahoo + comment) that 17-r1 N4 asked for; no secret |
| 2026-11-24 | 18 | Identical refusal: must the problem 'instance' match too? | yes \| all but instance | all but instance | instance is the request path by RFC 9457 |
| 2026-11-24 | 18 | Re-run the milestone review for the cleanup milestone after fix-forward 04-18? | full re-review \| gate only | gate only | 04-18 is a 1-file fix of review finding Mcleanup N4, already reviewed clean in 18-r1; lean checks |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| Merge queue gate should fail on conflict markers in any tracked file (docs too); 04-03's repair landed markers in docs/manual | scripts/check.sh (owner-edited) | Found while documenting 04-05 | 5 |  |  |
| Tidy-up follow-ups: CatalogSymbol.isin should be the shared-kernel ISIN type; port type MarketPrice vs glossary 'Latest price' naming; holdings_wiring builders repeat three adapters; unreachable raise in _problem | backend/src/app/portfolio/ | Review 14-r1 non-blocking | 15 |  |  |
| Move useRefreshQuotesOnOpen out of features/wallet | frontend/src/features/wallet | not in 04-16 acceptance criteria | 20 |  |  |
| Skeleton loading states per D00 on Wallet | frontend/src/features/wallet | not in 04-16 acceptance criteria | 60 |  |  |
| nl-NL thousands separator parsing in amount inputs | frontend amount parsing | only first comma becomes point; not in acceptance criteria | 20 |  |  |
| Give the Symbol advisory lock its own key prefix apart from the notifications lock | backend/src/app/platform/symbol_lock.py | 15-r1 N1 | 10 |  |  |
| Document DuplicateTransactionError on the record command and repository port | portfolio application | 15-r1 N2 | 5 |  |  |
| Map DuplicateTransactionError to 409 in the portfolio HTTP adapter | portfolio adapters/inbound | 15-r1 N3; spec 05 import will reach it | 15 |  |  |
| Replace the 0.5 s sleep in the Symbol removal race test with a deterministic wait | backend/tests/portfolio/test_symbol_removal_race.py | 15-r1 N5 | 15 |  |  |
| Test the removal-first race ordering | backend/tests/portfolio/test_symbol_removal_race.py | 15-r1 N6 | 30 |  |  |
| No-op edit should not publish TransactionEdited | portfolio edit_transaction | 15-r1 N7 | 15 |  |  |
| Test that two concurrent same-Symbol buys serialise on the lock | backend/tests/portfolio | 15-r1 N8 | 30 |  |  |
| Unsigned money formatters show -0.00 as minus zero; use signDisplay negative + test | frontend/src/lib formatters | 16-r1 N2 | 10 |  |  |
| Strengthen realized-gain total assertion | frontend WalletPage.test.tsx:179 | 16-r1 N3 | 10 |  |  |
| Rename refuse_changed_kind to refuse_changed_type_or_symbol (glossary) | backend portfolio edit_transaction.py | 16-r1 N4 | 5 |  |  |
| Make the page behind the delete dialog inert | frontend wallet delete dialog | 16-r1 N5 | 15 |  |  |
| Restore the Dashboard tiles test | frontend dashboard tests | 16-r1 N6 carried-over source leftover | 20 |  |  |
| Comment or assert that save ignores the passed ledger version once the repository instance loaded it | backend/src/app/portfolio/adapters/outbound/ledgers.py | 15-r2 N9 | 5 |  |  |
| Set MARKET_DATA_PROVIDER=fake in the gate env so the Wallet e2e journey runs instead of skipping | scripts/gate.sh (gate.env heredoc) | Agents may not edit scripts/; owner one-line change | 1 |  |  |
| Test that the market data provider defaults to yahoo; drop reasonless pyright ignores | backend/tests/marketdata/test_fake_provider.py:55-58, test_yahoo_provider.py:367 | 17-r1 N1 N2 | 10 |  |  |
| Log a warning at startup when MARKET_DATA_PROVIDER=fake | backend create_production_app | 17-r1 N3 | 5 |  |  |
| Wallet e2e: buy below the fake price so value proves market data; scope alert and tile locators; fix rerun comment | frontend/e2e/journey-wallet.spec.ts | 17-r1 N5 N6 N7 | 15 |  |  |
| Duplicate external reference aborts the whole transaction; import cannot skip and continue (savepoint via begin_nested, or reword context map) - decide when planning spec 05 | backend/src/app/portfolio/adapters/outbound/ledgers.py:102-108, docs/context-map.md | Mcleanup N1 | 20 |  |  |
| EditTransaction takes the Symbol lock after loading the ledger (ADR 0032 says before any read): reload after lock or reword ADR | backend/src/app/portfolio/application/edit_transaction.py:57-67 | Mcleanup N2 | 10 |  |  |
| ADR 0032 claims both race orders tested; also name record_sell and the lock-free delete | docs/adr/0032-symbol-lock-port-and-advisory-lock.md, docs/context-map.md | Mcleanup N3 N5 | 5 |  |  |
| preview_transaction: fold the double replaces-is-None test into one branch; comment why a kept Symbol needs no catalog check | backend/src/app/portfolio/application/commands/preview_transaction.py:30-36 | 18-r1 S1 S2 | 5 |  |  |

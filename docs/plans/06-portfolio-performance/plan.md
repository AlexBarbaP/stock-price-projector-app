# Plan: 06 Portfolio performance

**Spec:** [docs/specs/06-portfolio-performance.md](../../specs/06-portfolio-performance.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Daily performance series (value against net invested) through the API, and the performance section on the Wallet | 900 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | performance-series | Performance series: domain function, query, read adapter and endpoint | — | complex | | | 450 | M1 |
| 02 | performance-chart | Performance section on the Wallet: chart, zoom, tooltip, table, empty state | 01 | standard | ✓ | | 450 | M1 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

## Contracts with other specs

**Consumed**

- Spec 01: the session dependency; the Wallet route inside the app shell.
- Spec 03 (`marketdata` published application interface, `app.marketdata.application.api`):
  - `latest_prices(symbol_ids)` (`LatestPrice`: price, as-of, source, data age), for today's point and the data-age badge;
  - `adjusted_close_series_batch(symbol_ids, period: DateRange) -> Mapping[SymbolId, PriceSeries]`, one query (Grill Decision 6).
  - The frontend data-age badge component and the ECharts dependency (both introduced by 03).
- Spec 04 (`portfolio`): `cash_flows(period: DateRange | None) -> Sequence[CashFlow]` (`transaction_id`, `trade_date`, `type`, `symbol_id`, `quantity`, `gross_amount`, `fees`, `net_amount`) as the one transaction read; transaction types `buy`, `sell`, `fee`, `dividend`; transaction add, edit and delete mutations in the frontend, whose success invalidates the performance query; the Wallet screen and its performance slot (D05).
- Spec 05: the import confirm mutation, whose success also invalidates the performance query. If 05 lands after 06, 05's ticket 05 does this.

**Published**

- `GET /api/v1/performance`: `points: [{date, value, net_invested, difference, difference_pct}]`, `latest_price_date`, `data_age`, `missing_prices: [symbol_id]`. Not paginated: one bounded series (Grill Decisions 2 and 5).
- The `PortfolioPerformance` query (portfolio application layer; not used by other modules).

## Coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| Wallet shows value and net invested daily, from the first transaction to the latest price | 01, 02 |
| Hand-worked example histories match exactly | 01 |
| Weekends and holidays carry the last close forward | 01 |
| Recording or importing a transaction changes the series on the next load | 01, 02 |
| Zoom, exact values on hover, table alternative | 02 |
| One transaction query and one price query; N+1 detector passes | 01 |
| Data age shown when prices are stale | 01, 02 |
| Endpoint requires a session | 01 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | One price query per Symbol, as the spec body says, or one batch? | Per Symbol; batch | Batch | The N+1 detector fails a query shape repeated more than 3 times; Grill Decision 6. |
| 2026-11-23 | plan | Is ticket 01 `complex`? | standard; complex | complex | Financial series maths with property tests (BACKLOG: projection maths run on Opus). |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |

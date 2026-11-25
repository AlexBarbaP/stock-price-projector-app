# Plan: 06 Portfolio performance

**Spec:** [docs/specs/06-portfolio-performance.md](../../specs/06-portfolio-performance.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Daily performance series (value against net invested) through the API, and the performance section on the Wallet | 900 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | performance-series | Performance series: domain function, query, read adapter and endpoint | — | complex | | | 450 | M1 |
| 02 | performance-chart | Performance section on the Wallet: chart, zoom, tooltip, table, empty state | 01 | standard | ✓ | | 450 | M1 |
| 03 | adjusted-close-caveat | Manual: adjusted-close caveat and fee wording | — | standard |  |  | 20 | M1 |
| 04 | performance-backend-tidy | Performance backend tidy | — | standard |  |  | 60 | cleanup |
| 05 | performance-frontend-tidy | Performance frontend tidy | — | standard | ✓ |  | 40 | cleanup |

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

- `GET /api/v1/performance`: `points: [{date, value, net_invested, difference, difference_pct}]`, `latest_price_date` (Europe/Amsterdam date), `prices_as_of` (datetime, for the data-age badge), `data_age_seconds` (integer; named `data_age` before 06-01, renamed to match holdings and the badge), `missing_prices: [symbol_id]`. Not paginated: one bounded series (Grill Decisions 2 and 5).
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
| 2026-11-25 | 01 | Spec 05 is held on the owner's real samples; start the next spec? | wait \| start 06 (backlog allows the swap) | start 06 (backlog allows the swap) | Only 05-09 waits; 06 depends only on 04 (done) and D07 (approved); owner asked to continue spec after spec |
| 2026-11-25 | 01 | Name of the data-age field in GET /performance (plan says data_age)? | data_age; data_age_seconds | data_age_seconds (integer seconds) | Every other endpoint (holdings, symbols) uses data_age_seconds; the frontend DataAgeBadge already reads it. |
| 2026-11-25 | 01 | Which price sets latest_price_date and data age when several Symbols are held? | oldest Latest price among Symbols held today; newest | oldest, null when nothing is held today | Mirrors the holdings view's prices_as_of; staleness should show the worst case. |
| 2026-11-25 | 01 | difference_pct when Net invested is zero or negative? | null; signed percentage | null | No meaningful base once gains have been withdrawn past what was invested; the UI shows only the euro difference. |
| 2026-11-25 | 01 | Where does 'today' come from, and what if a held Symbol has no Latest price today? | Clock.today() (UTC) with carried close as fallback; Amsterdam date | Clock.today() (UTC); fall back to the carried-forward close | Clock port's existing contract; the Latest price already includes the last close, so the fallback only matters for odd data. |
| 2026-11-25 | 01 | Extend cash_flows or add a read adapter? | reuse TransactionReadModel.cash_flows; new adapter | reuse TransactionReadModel.cash_flows(None) | It already carries type, symbol, quantity, gross amount and fees in one query; no field was missing. |
| 2026-11-25 | 01 | Where does 'today' come from (revises the earlier Clock.today() decision after review B-1)? | Clock.today() (UTC); Amsterdam date of clock.now() | clock.now() in Europe/Amsterdam, via a portfolio-local OWNER_ZONE; latest_price_date in the same zone; prices_as_of datetime added for the data-age badge | Owner and brokers record local trade dates; the rest of the app decides calendar days in Amsterdam; marketdata's AMSTERDAM is not importable and a kernel helper needs an ADR. |
| 2026-11-25 | 02 | The performance API has no stale flag; how does the badge decide stale? | a) age >= 1 day in UI; b) never stale (neutral badge); c) add API flag | a | Presentation threshold only, mirrors the Holdings badge look; no API change in this ticket. Revisit if the API gains a flag. |
| 2026-11-25 | 02 | Where do the toggle and table live? | a) in PerformanceChart; b) in PerformanceSection | b | Keeps the lazy chunk a pure canvas chart and the table testable without echarts; PriceChart left untouched (echarts registration is idempotent). |
| 2026-11-25 | 02 | Performance stale badge: UI age threshold, Wallet's refresh flags, or a stale field from GET /performance? | age >= 1 day in UI \| anyHeldStale(refreshed, holdings) \| stale from the API | anyHeldStale(refreshed, holdings) | Replaces the earlier age-threshold decision: the API decides staleness (provider failure, F9) and the Holdings badge on the same page already uses it; no API change |
| 2026-11-25 | 03 | Docs-only fix-forward: run implementer and reviewer? | full pipeline \| doc-writer only | doc-writer only | No code changes; the doc-writer role check guards the scope; owner prefers lean checks |
| 2026-11-25 | 05 | How to tell a Symbol held today from one sold, without client maths? | shares non-zero on the API holdings row; new API field | holdings row whose shares string has a non-zero digit | Backend untouched; the API row is the source, the client only selects |
| 2026-11-25 | 04 | First Transaction dated after the Amsterdam today: empty series or run to its date? | run to first Transaction date; hide empty state | run to first Transaction date (one point at Latest price) | Chart and holdings total agree; no frontend change needed |
| 2026-11-25 | 04 | OWNER_ZONE duplication with marketdata | shared kernel (needs ADR); app/platform (application may not import); local alias with comment | local alias with comment | Import rules forbid the other homes; no ADR for one constant |
| 2026-11-25 | 04 | Re-review after the 04-r1 fix round? | round 2 review \| skip | skip | Fixes are mechanical (wiring function mirroring holdings_wiring, % from rounded figures test-first, error type, comment move), full make check green; owner prefers lean checks |
| 2026-11-25 | 05 | Milestone review for spec 06's cleanup milestone? | full milestone review \| gate only | gate only | Two small cleanup tasks, each reviewed on its own (04-r1, 05-r1); owner prefers lean checks |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| Plan's shared contract says data_age; the API field is data_age_seconds (fix the plan in 06-99-close) | docs/plans/06-portfolio-performance/plan.md | 01-r1 NB-4 | 2 |  |  |
| Plan's published contract should list prices_as_of; ticket 02 passes prices_as_of (not latest_price_date) to the data-age badge (fix with the data_age name in 06-99-close) | docs/plans/06-portfolio-performance/plan.md | 01-r2 NB-8 | 3 |  |  |
| Add a held field to HoldingResponse so the UI stops inferring 'held today' from the shares text; fix test name (it/they), add useEchart return type, test the Holdings badge for a sold Symbol | backend portfolio holdings response, frontend/src/features/wallet, lib/useEchart.ts | 05-r1 non-blocking | 30 |  |  |
| Trades dated after the Amsterdam today on two or more dates: the series ends at the first future date and misses later shares (holdings count them); pre-existing on main for any future-dated trade | backend/src/app/portfolio/domain/performance.py, application/queries/performance.py | 04-r1 n6 note | 20 |  |  |

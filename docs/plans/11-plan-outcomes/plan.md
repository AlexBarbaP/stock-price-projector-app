# Plan: 11 Plan outcomes: baseline and longevity

**Spec:** [docs/specs/11-plan-outcomes.md](../../specs/11-plan-outcomes.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Baseline comparison and longevity projection, pure functions to panels, with the yearly lifetime snapshot and the P1 timing extension | 1900 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | baseline-function | Pure baseline comparison function with the worked examples | — | complex | | | 250 | M1 |
| 02 | baseline-api | Baseline per year through the API | 01 | standard | | | 300 | M1 |
| 03 | longevity-functions | Pure longevity functions: combined series, seed, percentiles, years lasted | — | complex | | | 200 | M1 |
| 04 | longevity-projection | `ProjectLongevity` on `ValuationApi.simulate_gbm`, lifetime snapshots, API, P1 timing | 03 | complex | | ✓ | 450 | M1 |
| 05 | baseline-panel | Baseline panel on the Withdrawal plan screen | 02 | standard | ✓ | | 350 | M1 |
| 06 | longevity-panel | Longevity panel with what-if target and yearly snapshots | 04 | standard | ✓ | | 350 | M1 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

Spec 10 must be `done` before this plan builds (its `withdrawal` schema, `PlanRecalculated` and Withdrawal plan screen are reused).

## Coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| Per year with sales: actual average price and proceeds against the equal-monthly baseline at first trading-day closes | 01, 02, 05 |
| Current year shows months so far; years without sales show an empty state | 01, 02, 05 |
| Longevity median and pessimistic years at the yearly target, seeded Monte Carlo over the Max period | 03, 04, 06 |
| Target or holdings change updates longevity; what-if target without saving | 04, 06 |
| Yearly projected lifetime stored | 04, 06 |
| F35 notice on both panels; table alternative for charts | 05, 06 |
| P1 timing test includes longevity, under 1 s | 04 |
| `openapi.json` and client updated; manual explains both views | 02, 04 (codegen); 05, 06 (manual) |

## Contracts with other specs

Upstream names marked *assumed* are not fixed in that spec's Grill Decisions yet; the implementer adapts the outbound adapter if the upstream plan differs, never the domain.

**Consumed**

| From | Name | Assumed shape |
| --- | --- | --- |
| 04 | `PortfolioApi.cash_flows(period: DateRange \| None) -> Sequence[CashFlow]` | Sells with `trade_date`, `symbol_id`, `quantity`, `gross_amount` (quantity × price). |
| 04 | `PortfolioApi.holdings() -> HoldingsView` | `symbol_id`, `shares`, `current_value`. |
| 03 | `MarketdataApi.adjusted_close_series(symbol_id, period: DateRange) -> PriceSeries` | As in 03 Grill Decision 13 (`points: Sequence[PricePoint(day, close)]`). |
| 03 / 12 | `MarketdataApi.adjusted_close_series_batch(symbol_ids, period: DateRange) -> Mapping[SymbolId, PriceSeries]` | *Assumed.* One query for many symbols, so the N+1 detector passes with more than 3 held symbols. Spec 12 (Grill Decision 19) plans the same batch variant; whichever of 11 and 12 builds first adds it to `marketdata`'s published interface (ticket 02 here) under this name. |
| 08 | `ValuationApi.simulate_gbm(request: GbmSimulationRequest) -> GbmSimulationResult` | *Assumed* (owner decision: the published seeded GBM primitive). `GbmSimulationRequest(daily_values: Sequence[Decimal], start_value: Decimal, monthly_withdrawal: Decimal, paths: int, horizon_months: int, seed: int)`: drift and volatility estimated from the series' daily log returns (252 trading days a year); each month withdraws first, then grows. `GbmSimulationResult(drift_annual: float, volatility_annual: float, months_paid: tuple[int, ...])`, one entry per path, `horizon_months + 1` meaning not depleted. A flat series gives zero drift and volatility. If 08's plan exposes only plain price paths, ticket 04 here raises it as a hard stop (`agent`) rather than writing a second GBM. |
| 08 | P1 timing test (the projection timing test from 08, extended by 09) | *Assumed* one test file in `backend/tests/` that times the live projection; ticket 04 adds the longevity call. |
| 10 | `PlanRecalculated`, `RecalculatePlan`, `WithdrawalYear`, the Withdrawal plan screen and its `AdviceNotice` | As in plan 10's Contracts. |

**Published**

| Kind | Name | Notes |
| --- | --- | --- |
| HTTP | `GET /api/v1/withdrawal/baseline?cursor=&limit=` | One item per year with sales, latest first: per symbol actual and baseline average price and proceeds, difference € and %, flagged months; total proceeds. |
| HTTP | `GET /api/v1/withdrawal/longevity?target=` | Median and pessimistic years (or `beyond_horizon`), paths, horizon, percentile, history start date, drift and volatility, as-of price date; `target` optional (what-if, never stored). |
| HTTP | `GET /api/v1/withdrawal/lifetime-snapshots?cursor=&limit=` | One per year, latest first. |
| Aggregate | `LifetimeSnapshot` (per year, `withdrawal` schema) | Refreshed by withdrawal's own `PlanRecalculated` handler. |
| Events | none new | |
| Dashboard / Settings | none | Both panels live on the Withdrawal plan screen. |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | Where does the yearly lifetime snapshot get written? | On every longevity read; handler on `PlanRecalculated` | Handler on `PlanRecalculated` | Keeps the query side read-only (A4); the plan recalculates on every holdings and target change. |
| 2026-11-23 | plan | Longevity cache: table or in process? | Table in `withdrawal`; in-process LRU | In-process LRU | One user, one process; the simulation fits P1 anyway; no extra schema. |
| 2026-11-23 | plan | One milestone or two? | Two; one | One (≈1,900 lines) | Fits the ≈2,000-line milestone size. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |

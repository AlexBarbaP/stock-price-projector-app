# Plan: 10 Withdrawal plan

**Spec:** [docs/specs/10-withdrawal-plan.md](../../specs/10-withdrawal-plan.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Planning function, withdrawal year and scaling, plan snapshots, recalculation on events and record sale, all through the API | 1750 |
| M2 | Settings section, Withdrawal plan screen, record-sale sheet with e2e journey 3, Dashboard tiles | 1400 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | plan-function | Pure planning function `plan_withdrawals` with the worked examples and properties | — | complex | | | 450 | M1 |
| 02 | year-and-scaling | Withdrawal year and scaling settings: aggregates, schema, API | — | standard | | ✓ | 400 | M1 |
| 03 | plan-snapshots | Recalculate and store plan snapshots; current plan and history API; `PlanRecalculated` | 01, 02 | complex | | ✓ | 550 | M1 |
| 04 | recalc-on-events | Recalculate on transaction and valuation-settings events | 03 | standard | | | 150 | M1 |
| 05 | record-sale-api | Record sale through `PortfolioApi.record_sell`, returning the new plan | 03 | standard | | | 200 | M1 |
| 06 | settings-section | Withdrawal section on the Settings screen | 02 | standard | ✓ | | 300 | M2 |
| 07 | plan-screen | Withdrawal plan screen: summary, month table, skips, history, empty state, notice | 03 | standard | ✓ | | 550 | M2 |
| 08 | record-sale-sheet | Record-sale sheet on the plan and e2e journey 3 | 05, 07 | standard | ✓ | | 250 | M2 |
| 09 | dashboard-tiles | Dashboard "This month's plan" and "Yearly progress" tiles with the quick action | 08 | standard | ✓ | | 300 | M2 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

## Coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| Yearly target in € and dividends flag (default yes) per calendar year | 02, 06 |
| Every month to December with amount, ETF(s), whole shares and the 1-month high target as limit price | 01, 03, 07 |
| Monthly amount = target still to withdraw ÷ months left, scaled; underpriced never suggested | 01, 03 |
| Descending score within a month; no holding below zero | 01 |
| Shortfall spread over the months left, no carry-over | 01 |
| Withdrawn so far, target and projected year-end shown | 03, 07, 09 |
| Record sale on the plan and the Dashboard, creates a sell, plan recalculates | 05, 08, 09 |
| Recalculates after recorded, edited or deleted transactions and relevant settings changes | 03, 04 |
| Plan history lists past snapshots | 03, 07 |
| Dashboard "This month's plan" and "Yearly progress" tiles | 09 |
| F35 notice on the plan and the Dashboard tiles | 07, 09 |
| Property tests, e2e journey 3, `openapi.json` and client, user manual | 01, 08; codegen in 02, 03, 05; manual in 06–09 |

## Contracts with other specs

Names below are used exactly in the tickets. Upstream names marked *assumed* are not yet fixed in that spec's Grill Decisions; if the upstream plan names them differently, the implementer adapts the adapter, not the domain.

**Consumed**

| From | Name | Assumed shape |
| --- | --- | --- |
| 02 | `app.ports.events`: `DomainEvent`, `EventPublisher`, `Subscription`; `app.platform.events` table and migration helper; `Dispatcher.run_once()` | As in 02 Grill Decisions 7–9. The dispatcher owns the inbox, so a duplicate delivery never reaches the handler. |
| 04 | `PortfolioApi` (`app.portfolio.application.api`, async) `.holdings() -> HoldingsView` | Rows with `symbol_id`, `shares: Decimal`, `current_value: Money \| None` (None while a price is missing: excluded from the weighting). |
| 04 | `PortfolioApi.cash_flows(period: DateRange \| None) -> Sequence[CashFlow]` | `trade_date`, `type` (`sell`, `dividend`, …), `symbol_id`, `net_amount: Money`. Withdrawn = Σ sell `net_amount` (+ dividends when the flag is on). |
| 04 | `PortfolioApi.record_sell(command: RecordSell) -> TransactionRecordedResult` | `RecordSell(symbol_id, trade_date, quantity, price, fees)`; oversell raises the portfolio domain error that maps to a 422 problem. |
| 04 | Events `TransactionRecorded`, `TransactionEdited`, `TransactionDeleted` | Carry transaction snapshots (04 Grill Decision 9); 10 only needs the year of the trade dates. |
| 05 | `TransactionsImported` | *Assumed* one event per committed import with the trade-date range. Subscribed only if 05 has landed; otherwise a leftover. |
| 04 (frontend) | `TransactionFormSheet` with `lockedType`, `initialValues` | *Assumed* to also accept an `onSubmit` override; ticket 08 adds that prop if missing. |
| 08 | `ValuationApi` (`app.valuation.application.api`, async) `.window_valuations(symbol_ids: Sequence[SymbolId], window: SellWindow) -> WindowValuations` | *Assumed.* One call for the batch. `WindowValuations.items: Mapping[SymbolId, SymbolWindowValuation]` with `score: int \| None`, `label: ValuationLabel \| None`, `high_target: Money \| None`, `period: AnalysisPeriod` (the period suggested for the window), from the target source with its fallback; `WindowValuations.thresholds: LabelThresholds(overpriced_above: int, underpriced_below: int)`. Called with `SellWindow.months(1)`. |
| 08 | `ValuationSettingsChanged` | Any change of target source, weights, thresholds or suggested periods. |
| 01 / D00 / 08 (frontend) | Dashboard tile grid, Settings section layout, `AdviceNotice`, `ValuationLabelBadge` | *Assumed* component names; the implementer uses whatever 01/08 shipped. |

**Published**

| Kind | Name | Notes |
| --- | --- | --- |
| Event | `PlanRecalculated` (`app.withdrawal.application.api`) | `snapshot_id`, `year`, `plan_month` (`YYYY-MM`), `trigger`, `current_month_sales: tuple[PlannedSale, ...]` (`symbol_id`, `shares`, `limit_price`). Consumed by spec 11 (lifetime snapshot) and available to spec 12. Published only when a new snapshot is stored. |
| Not published here | `PlanMonthStarted`, `LimitPriceReached` | Spec 12 (its Grill Decisions 12, 13) adds them inside `withdrawal`, from the daily trigger, using `RecalculatePlan` and the stored snapshots. |
| Use case (in module) | `RecalculatePlan.execute(trigger: PlanTrigger) -> PlanSnapshotId \| None` | `PlanTrigger` values: `sale-recorded`, `transactions-changed`, `target-changed`, `scaling-changed`, `valuation-settings-changed`; spec 12 adds `prices-updated`. Returns None when nothing changed or no target. |
| HTTP | `GET`/`PUT /api/v1/withdrawal/years/{year}` | `target` (€), `dividends_count`, read-only `previous_target`. |
| HTTP | `GET`/`PUT /api/v1/withdrawal/settings` | `scaling.overpriced`, `scaling.on_price`, `scaling.underpriced`. |
| HTTP | `GET /api/v1/withdrawal/plan` | `status` (`ok` or `no-target`), summary (`withdrawn_so_far`, `target`, `projected_year_end`), months (past, current, future), sales, skips, portfolio label and multiplier. |
| HTTP | `GET /api/v1/withdrawal/plan/history?cursor=&limit=` | Snapshot summaries, latest first. |
| HTTP | `POST /api/v1/withdrawal/sales` | Returns the plan as `GET /plan` does (201). |
| Dashboard | `ThisMonthPlanTile`, `YearlyProgressTile` | With the Record sale quick action and the advice notice. |
| Settings | Withdrawal section (`WithdrawalSettingsSection`) | Target, dividends toggle, scaling multipliers. |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | Who publishes `PlanMonthStarted`? | Spec 10; spec 12 | Spec 12 | Spec 12's grill ties it to the daily trigger and stores the last announced month; 10 provides the snapshots and `RecalculatePlan`. |
| 2026-11-23 | plan | How does the record-sale request avoid two snapshots (its own recalculation plus the `TransactionRecorded` handler)? | Skip the handler for sales from 10; inputs fingerprint | Inputs fingerprint on the snapshot | One rule also makes every other repeated recalculation a no-op. |
| 2026-11-23 | plan | One task or two for UI and API? | Vertical per feature; API first then UI | API in M1, screens in M2 | W9 allows one UI task in flight; the screens need the whole API to be useful. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |

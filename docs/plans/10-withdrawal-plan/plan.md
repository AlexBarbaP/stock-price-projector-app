# Plan: 10 Withdrawal plan

**Spec:** [docs/specs/10-withdrawal-plan.md](../../specs/10-withdrawal-plan.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Planning function, withdrawal year and scaling, plan snapshots, recalculation on events and record sale, all through the API | 1750 |
| M2 | Settings section, Withdrawal plan screen, record-sale sheet with e2e journey 3, Dashboard tiles | 1400 |
| cleanup | Run-time tasks added during the build | 0 |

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
| 10 | withdrawal-backend-tidy | Withdrawal backend tidy | — | standard |  |  | 200 | cleanup |
| 11 | withdrawal-frontend-tidy | Withdrawal frontend tidy | — | standard | ✓ |  | 200 | cleanup |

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
| Use case (in module) | `RecalculatePlan.execute(trigger: PlanTrigger, *, year: int \| None = None) -> PlanSnapshotId \| None` | `PlanTrigger` values: `sale-recorded`, `transactions-changed`, `target-changed`, `scaling-changed`, `valuation-settings-changed`, `first-view` (first view, and first view in a new month; added by task 10-03); spec 12 adds `prices-updated` (its plan expects a `daily` trigger with a trading day — reconcile when spec 12 starts). Only the current year recalculates. Returns None when nothing changed or no target. |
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
| 2026-11-26 | 01 | How is the fractional holdings-weighted portfolio score classified by the integer label thresholds? | Round half-even to a whole score, then classify; compare the Decimal directly; truncate | Round half-even to a whole score, then classify (strictly above/below) | Matches valuation, which rounds scores half-even before choosing a label (ADR 0044); E4's 35.2 becomes 35, overpriced. 33.5 -> 34 overpriced, 32.5 -> 32 on price, tested. |
| 2026-11-26 | 01 | Does withdrawal.domain import valuation's LabelThresholds/ValuationLabel or define its own? | Own copies in withdrawal.domain.portfolio_label; import app.valuation.application.api in the domain | Own copies (ValuationLabel, LabelThresholds, ValuationScaling) in withdrawal.domain.portfolio_label | Ticket 01 says the domain imports no other module; the use case (ticket 03) maps valuation's published types onto them. |
| 2026-11-26 | 01 | Which reasons does a current or future month give when it suggests nothing? | Only portfolio-underpriced and no-valuation; a full set | NothingToSellReason: no-valuation, target-reached, portfolio-underpriced, scaled-to-zero, month-covered, no-eligible-etf, below-one-share (checked in that order) | Spec user story 32 wants every empty month explained; E6 fixes portfolio-underpriced and E7's covered October needs its own reason. |
| 2026-11-26 | 01 | What do PlanInputs reject? | Accept anything and clamp; reject inconsistent inputs in the constructor | Reject: target not EUR or < 0, withdrawn months after today's month or repeated, negative withdrawn amounts, any non-target currency, duplicate Symbols, holdings with shares <= 0 | Invariants in constructors (CLAUDE.md). The use case passes only this year's cash flows up to today and only held Symbols; a high target in another currency must be mapped to None (no-limit-price) by the use case. |
| 2026-11-26 | 01 | Which months does Plan hold? | Current to December only; all twelve with past ones showing withdrawn | All twelve; PlanMonthKind past/current/future; past months carry only withdrawn | Ticket lists PlanMonth (past, current, future); Grill Decision 8 says past months show what was actually withdrawn. |
| 2026-11-26 | 01 | When a scored ETF is listed as skipped in a month? | Only when reached in the allocation; every month, for every ineligible ETF | Every current or future month lists every ineligible ETF with its reason, evaluated at that month's start (no-shares uses holdings left after earlier months) | E4 lists C as underpriced although the amount ran out first; consistent output for the plan screen. |
| 2026-11-26 | 02 | Multiplier display scale | as sent\|always 2 dp | always 2 dp | PUT and GET round-trip identically |
| 2026-11-26 | 02 | Year and target bounds | open\|2000-2100, 12 digits 2 dp | 2000-2100, 12 digits 2 dp | Sane bounds matching the column type |
| 2026-11-26 | 02 | Publish events from SetYearlyTarget/SetValuationScaling now? | now\|in ticket 03 | in ticket 03 | Ticket 02 needs only the event tables; triggers belong to ticket 03's RecalculatePlan |
| 2026-11-26 | 03 | Which trigger does a snapshot stored by GET /plan on first view record? | new value first-view; reuse target-changed | new PlanTrigger first-view | The history timeline should say why the snapshot exists; no listed trigger fits a first view. |
| 2026-11-26 | 03 | How do SetYearlyTarget and SetValuationScaling trigger RecalculatePlan without one command changing two aggregates? | inbound adapter runs the command then RecalculatePlan in the same request; new domain events with a handler | adapter runs both use cases in sequence in one unit of work | No new event names; each use case still changes one aggregate; the event route arrives with ticket 04's handlers if needed. |
| 2026-11-26 | 03 | Does a target saved for a year other than the current Withdrawal year recalculate? | only the current year; always | only the current year (RecalculatePlan.execute(trigger, year=...) returns None otherwise) | The plan covers the current Amsterdam year only; a stored snapshot labelled target-changed would be misleading. |
| 2026-11-26 | 03 | What goes into the inputs fingerprint? | plan month; exact date | SHA-256 over target, flag, scaling, thresholds, withdrawn per month, holdings with valuations, and the plan month (YYYY-MM) | Grill Decision 5 names the plan month; a later day in the same month with the same inputs gives the same plan. |
| 2026-11-26 | 03 | A month whose sells net below zero (fees above proceeds)? | clamp to zero; reject | clamp the month's sum to 0 after rounding to cents | WithdrawnInMonth requires >= 0 and the plan must not fail on an odd ledger. |
| 2026-11-26 | 03 | Target/scaling change recalculates the plan: synchronously in the PUT or via in-module events? | synchronous with exception ADR and savepoint\|in-module events handled by the dispatcher | in-module events handled by the dispatcher | Reviewer's preferred fix; ADR 0018 one transaction per command, ADR 0050 already anticipates events; a recalc failure can't lose the owner's save |
| 2026-11-26 | 03 | Which trigger does GET /plan record when it recomputes because the latest snapshot is from an earlier month? | first-view; a new month-started value | first-view (first view of the current plan month) | Keeps one extra trigger value beyond the Contracts; spec 12 adds its own month trigger with PlanMonthStarted. |
| 2026-11-26 | 03 | Where do YearlyTargetSet and ValuationScalingSet live? | application/api.py; a module-internal file | application/api.py, beside PlanRecalculated | The codebase convention (app.ports.events docstring) puts every concrete event class in the publisher's application/api.py; payloads carry no amounts. |
| 2026-11-26 | 03 | Review round 2 after the events fix? | round 2\|skip; milestone review covers it | skip; milestone review covers it | Lean checks: fix follows the reviewer's preferred design exactly and is pinned by dispatcher and failure tests; the M1 milestone review will look at the event wiring end to end |
| 2026-11-26 | 04 | catch_up=True for the withdrawal subscriptions on portfolio transaction events and ValuationSettingsChanged? | catch_up=False;catch_up=True | catch_up=False | A recalculation reads current portfolio and valuations, not the event, so replaying history adds nothing; the first-view trigger computes the plan and the inputs fingerprint makes extra runs no-ops. |
| 2026-11-26 | 04 | Ticket says a transaction in another year does not recalculate; spec says recalc after any transaction | keep current-year filter\|drop the filter, fingerprint stores nothing when inputs are unchanged | drop the filter, fingerprint stores nothing when inputs are unchanged | Holdings count all years; a back-dated edit or import changes the plan. The ticket line is read as 'stores no snapshot when inputs are unchanged' |
| 2026-11-26 | 04 | catch_up for the withdrawal transaction subscriptions (replaces the earlier catch_up=False decision), and the current-year filter? | per-event catch_up=False;batch handlers with catch_up=True on transaction events | subscribe_many, catch_up=True on the four transaction subscriptions, none on ValuationSettingsChanged; no current-year filter | Batching makes catch-up cost one recalculation per pass and the fingerprint stores nothing for unchanged inputs; holdings are cumulative so back-dated transactions change the plan. |
| 2026-11-26 | 05 | How does the portfolio's refusal reach HTTP without withdrawal importing portfolio errors in its adapter? | Outbound adapter translates to SaleRefusedError; inbound imports portfolio errors | Outbound adapter translates to SaleRefusedError | Keeps the application layer free of portfolio types; oversell keeps portfolio's 422 negative-holding shape and message. |
| 2026-11-26 | 04 | Review round 2 after batching and filter fixes? | round 2\|skip | skip | Lean checks: both blockers fixed as prescribed with new batch and back-dated tests; the queue gate runs make check; M1 milestone review follows |
| 2026-11-26 | 05 | Record sale: how to return the updated plan without risking a double sell | one failure → 500\|best-effort plan step in a savepoint; on failure 201 with latest stored plan and a plan_pending flag | best-effort plan step in a savepoint; on failure 201 with latest stored plan and a plan_pending flag | The sale commits in portfolio's own unit of work; a plan failure must never invite a retry that records a second sell (05-r1 S1); Grill Decision 13 wants the plan in the response |
| 2026-11-26 | 05 | Concurrent recalculations (request + TransactionRecorded handler) could store two snapshots | accept\|serialise per year with pg_advisory_xact_lock | serialise per year with pg_advisory_xact_lock | Grill Decision 5: one snapshot per input change (05-r1 S2) |
| 2026-11-26 | 05 | Review round 2 after the three fixes? | round 2\|skip; M1 milestone review covers it | skip; M1 milestone review covers it | Lean checks: fixes follow the reviewer's prescriptions (savepoint + plan_pending, advisory lock, problem passthrough) with tests; the M1 milestone review checks the cross-module flow |
| 2026-11-26 | 05 | Implementer role check flags docs after the repair squash | send back\|accept | accept | Docs are the doc-writer's checked commit folded in by the standing squash; only the generated client conflicted |
| 2026-11-26 | 06 | One form or two for target and multipliers? | one form, two PUTs\|two forms each with its own Save | two forms each with its own Save | Avoids a half-saved state when one of two PUTs fails |
| 2026-11-26 | 06 | Fix the Dutch thousands-point parsing ('12.000' saved as 12) now or leave it as a leftover? | leftover\|shared nl-NL parser now for all Settings sections | shared nl-NL parser now for all Settings sections | A target 1,000x too small silently changes the plan; third copy of the same parser (spec 07 leftover, 06-r1 #1) |
| 2026-11-26 | 06 | Review round 2 after the shared-parser fix? | round 2\|skip | skip | Lean checks: prescribed fix with unit tests for the parser and per-section tests; the M2 milestone review covers the settings screens |
| 2026-11-26 | 07 | Progress bar on the plan summary needs withdrawn/target ratio | client-side ratio\|omit the bar, show figures only | omit the bar, show figures only | No arithmetic in the UI; the API sends no ratio. Figures and soft-target note carry the same information. |
| 2026-11-26 | 07 | Progress bar: leave out, compute in UI, or API sends the ratio? | leave out\|compute in UI\|API sends summary.progress | API sends summary.progress | Meets D09 without UI maths; the ticket 09 Dashboard yearly-progress tile reuses it (07-r1 a) |
| 2026-11-26 | 07 | Cap the progress ratio at 1? | cap at 1\|uncapped | cap at 1 | It drives a 0..1 progress bar; the shortfall and withdrawn figures still show the exact amounts. |
| 2026-11-26 | 07 | Review round 2 after paging and progress fixes? | round 2\|skip; M2 milestone review covers it | skip; M2 milestone review covers it | Lean checks: blocker fixed as prescribed with a next_cursor test; progress field tested backend and frontend |
| 2026-11-26 | 08 | Add the D09 Status column (planned/recorded) to the month table? | add it\|skip it | skip it | The plan API carries no per-sale recorded flag and the ticket does not ask for it; recorded sales already show as Withdrawn. |
| 2026-11-26 | 08 | Make journey 3 calendar-independent | fake listing anchored to today\|fixed gate clock\|threshold -99 workaround | fake listing anchored to today | Reviewer's best option; stable valuation on every run with no clock plumbing (08-r1 blocking) |
| 2026-11-26 | 08 | Review round 2 after the stable-listing fix? | round 2\|skip | skip | Lean checks: the one blocker is fixed as decided, with a multi-date not-underpriced test and a passing gate (6/6); M2 milestone review follows |
| 2026-11-26 | 09 | No-target state on the Dashboard plan tiles | first-run card change\|tile-level link to Settings with onHasData(false) | tile-level link to Settings with onHasData(false) | Keeps the first-run card logic untouched; each tile guides to the target setting |
| 2026-11-26 | 09 | Review round 2 after tile-order fix? | round 2\|skip | skip | Lean checks: a swap of two order values pinned by a new order test, plus small nits; M2 milestone review follows |
| 2026-11-26 | 11 | The sheet's prefill is now Dutch in edit mode too, so two Wallet assertions on '40.000000' changed to '40,000000' | Dutch prefill for add and edit\|Dutch only when prefilled from a suggested sale | Dutch prefill for add and edit | One display rule for the sheet; the submitted values are unchanged |
| 2026-11-26 | 11 | Where does the sheet's default trade date come from (n20), and the year when the plan fails (n17)? | Server day via a new field\|Browser's today and year as fallback | Browser's today and year as fallback | No endpoint gives the server's day or the year without a recalculation; a backend field is outside this frontend task. The plan's year is used whenever it loads |
| 2026-11-26 | 11 | Rename Advice to AdviceNotice (n20)? | Rename in code\|Record name in plan | Rename in code | Matches spec 11's plan; two call sites |
| 2026-11-26 | 10 | OversellProblem: reuse portfolio's NegativeHoldingProblem schema? | reuse\|keep own schema with same fields | keep own | NegativeHoldingProblem lives in portfolio's HTTP adapter, not in its published application API; importing it would be a cross-module adapter import. |
| 2026-11-26 | 10 | Sale snapshot trigger label race (sale-recorded vs transactions-changed) | force deterministic\|document the race | document | Either path stores the same plan; forcing the label would need coordination between the dispatcher and the request; documented in RecordSale. |
| 2026-11-26 | 10 | Bound for the batch per-event fallback | retry batch once then dead-letter batch\|stop per-event retries after 3 failures | stop per-event retries after 3 failures (BATCH_FALLBACK_FAILURES) | Keeps ADR 0041 isolation of a single poison event; one cause now costs at most 1 batch + 3 single calls per pass instead of 1 + N. Dead letters remain one per delivery. |
| 2026-11-26 | 10 | n4: reason when the amount rounds to 0.00 with a positive multiplier | scaled-to-zero\|month-covered | month-covered | scaled-to-zero and portfolio-underpriced now need a multiplier of 0; a rounding-only zero is month-covered. |
| 2026-11-26 | 11 | Review round 2 after the parser fix? | round 2\|skip | skip | Lean checks: exact regex fix prescribed by the reviewer with unit and sheet tests; the cleanup gate runs journey 3 |
| 2026-11-26 | 10 | Batch fallback bound (supersedes the earlier '1 batch + 3 single calls' entry) | dead-letter rest\|charge rest\|rest batch then defer uncharged | rest batch then defer uncharged | After 3 single failures, one rest-batch call; if it fails the rest are deferred without an attempt, so good events are never dead-lettered unhandled (10-r1 B1, verified by 10-r2 stress test) |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| Close task: plan Contracts list PlanTrigger first-view and RecalculatePlan.execute(trigger, year=None) | docs/plans/10-withdrawal-plan/plan.md | Plan files change only in 10-99-close (03-r1 P1) | 4 |  |  |
| Spec 12 plan expects a daily trigger with a trading day; spec 10 Contracts say prices-updated — reconcile before spec 12 | docs/plans/12-*; docs/plans/10-withdrawal-plan/plan.md | M1 L8 | 5 |  |  |
| A Withdrawal year cannot be deleted, so e2e journey 3 leaves this year's target on the throwaway stack | frontend/e2e/journey-3-withdrawal-plan.spec.ts | no delete endpoint for a year target | 5 |  |  |
| D09 shows a planned/recorded Status column; the plan API has no per-sale recorded flag (decision 35). Add the flag or update D09 | docs/specs/D09-withdrawal-plan.md; backend withdrawal plan | 08-r1 (e) | 30 |  |  |
| A failed batch still dead-letters one delivery per event after 5 passes (up to N dead letters and notifications for one cause) | backend/src/app/platform/events/dispatcher.py | n11 bounds handler calls only; aggregating dead letters needs an ADR 0041 change | 40 |  |  |
| Dispatcher: fix BATCH_FALLBACK_FAILURES docstring; deferral log uses the rest call's error; DispatchReport counts deferred events | backend/src/app/platform/events/dispatcher.py:76 | 10-r2 non-blocking | 15 |  |  |
| Manual nothing-to-sell table order (no-valuation before target-reached) vs code; glossary carries task history; progress_of could live on the domain Plan | docs/manual/withdrawal.md:57; docs/GLOSSARY.md; withdrawal/application/get_current_plan.py | Mcleanup L1-L3 | 10 |  |  |

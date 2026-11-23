# Plan: 12 Daily recalculation and alerts

**Spec:** [docs/specs/12-daily-recalculation-alerts.md](../../specs/12-daily-recalculation-alerts.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

Each ticket after 01 is one step of the daily event chain, built end to end from the event it consumes to the notification it raises, and tested at seam 1 (the chain with a real database) and seam 2 (the pure decision rules). Grill Decisions 8–19 hold the rules the tickets share.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Daily chain from prices to labels, cache, plan and the three alerts, idempotent through catch-up, with metrics and docs | 1710 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | daily-prices-event | Daily chain harness and `DailyPricesUpdated` contract check (03 publishes it) | — | standard | | | 40 | M1 |
| 02 | label-change-alert | Daily label recalculation, net label change and its notification | 01 | complex | ✓ | ✓ | 480 | M1 |
| 03 | precompute-cache | Precompute the sell-window presets with accuracy, prune, rerun on settings change | 02 | standard | | | 350 | M1 |
| 04 | plan-month-alert | Daily plan recalculation and the "new plan month" notification | 03 | standard | ✓ | ✓ | 370 | M1 |
| 05 | limit-price-alert | Limit-price check on the latest day and its notification | 04 | standard | ✓ | | 270 | M1 |
| 06 | chain-metrics-docs | Catch-up and failure tests over the whole chain, step metrics, manual and ADR | 05 | standard | | | 200 | M1 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

The chain is sequential by nature (each step consumes the previous step's event), so the graph is a line. 03 sits before 04 because the plan reads the 1-month targets that 03 puts in the cache; 04 before 05 because the limit check runs on the plan 04 recalculates. 02 is `complex`: the as-of-day recalculation, the never-backwards guard and the net-change rule are where a catch-up bug would hide.

## Contracts with other specs

Names below are assumed from the upstream specs as drafted on 2026-11-23. If an upstream grill renames one, the ticket follows the upstream name and records the change with `python3 scripts/backlog_report.py decision ...`.

### Consumed

| From | Name | Kind | Used by | Assumption |
| --- | --- | --- | --- | --- |
| 02 | `DomainEvent`, `EventPublisher`, `Subscription` (`app/ports/events.py`); `app.platform.events` table helper; dispatcher | infrastructure | 01–06 | Concrete events live in the publisher's `application/api.py`. The dispatcher owns the inbox: it inserts `(handler, event ID)` and runs the handler in one transaction (02 Grill Decision 9). A module adds the event tables with its own migration the first time it publishes or subscribes (02 Grill Decision 7). The job run ID travels in 12's event payloads for metrics. |
| 02 | `Dispatcher.run_once()` with `FixedClock` | test support | 02–06 | Called until it delivers nothing, to drain the chain (02 Grill Decision 6). |
| 02 | `RaiseNotification`; notification shape (kind, severity, title, message, link = screen name + optional ID, source event ID unique) | use case in `notifications` | 02, 04, 05 | 12 adds an optional `dedup_key` (Grill Decision 14): a rerun day or settings rerun publishes a new event ID, so the source event ID alone does not dedup. |
| 02 | Notification kind enum and the list's icon mapping | API enum, frontend | 02, 04, 05 | 02 ships only its own kinds (02 Grill Decision 13); tickets 02, 04 and 05 each add one kind and its icon (hence `UI`). |
| 02 | `EventDeadLettered` → dead-letter notification; `NotificationsApi.report_unhandled_error(...)` (throttled per fingerprint, no outbox event) | event, published interface | 02–06 | As in 02 Grill Decisions 10–12. |
| 03 | Daily job: `UpdateDailyPrices`, job-run table per trading day, catch-up as one run per missed day, job correlation ID | use case | 01 | Catch-up processes missed days oldest first, one job run each, so the run's last day is the latest. |
| 03 | `PricesUpdated` (Symbol, last price date), per Symbol | event | not consumed | Kept for other subscribers. See inconsistency 1. |
| 03 | Published interface: latest price and data age for Symbol IDs (batch); adjusted close series for a Symbol and a DateRange | `marketdata.application.api` | 02, 03, 05 | 03 provides `adjusted_close_series_batch(symbol_ids, period)` and `added_symbol_ids()`. |
| 03 | Published symbol lookup (names for Symbol IDs, batch) | `marketdata.application.api` | 02, 05 | Used by `notifications` for message text: 03's `symbol_summaries(symbol_ids)`. |
| 08 | `ProjectSymbol` and its result, hybrid cache repository keyed (symbol, model, period, window, parameters hash, last price date), `SuggestPeriod`, label store, `ValuationLabelChanged` (symbol, old label, new label), `ValuationSettingsChanged`, the sell-window preset list | `valuation` | 02, 03 | The label publication moves to the daily recalculation (Grill Decision 10). If 08 publishes the event on live reads, 02 removes that path. |
| 09 | Accuracy inside the cached projection result | `valuation` | 03 | Precompute stores it by calling the projection with accuracy, no new accuracy code. |
| 10 | Plan recalculation use case, `PlanRecalculated`, plan snapshot (months, suggested sales with symbol, whole shares, limit price), `withdrawal` current-plan query | `withdrawal` | 04, 05 | The recalculation accepts a trigger tag (`daily`) and the trading day, and reads the 1-month targets through `valuation`'s published interface. |

### Published by this spec

| Name | Module | Payload | Consumers |
| --- | --- | --- | --- |
| `DailyPricesUpdated` | `marketdata` | trading day, Symbol IDs updated, `is_latest`, job run ID | `valuation` |
| `ValuationLabelChanged` (extended) | `valuation` | symbol, old label, new label, score, price date | `notifications` |
| `ValuationsRecalculated` | `valuation` | trading day, Symbol IDs recalculated, `is_latest`, source (`daily` or `settings`) | `withdrawal` |
| `PlanMonthStarted` | `withdrawal` | plan month, plan snapshot ID, month amount | `notifications` |
| `LimitPriceReached` | `withdrawal` | symbol, plan month, close, limit price, price date | `notifications` |
| `PlanRecalculated` (from 10, trigger `daily`) | `withdrawal` | as in 10 | none new |

### Cross-spec inconsistencies to resolve

1. **Per-Symbol vs per-day trigger.** 03 publishes `PricesUpdated` per Symbol; 12 needs one event per trading day that knows whether it is the latest day of a catch-up. Resolved here by `DailyPricesUpdated` (ticket 01, Grill Decision 9). The context-map arrow `marketdata -- PricesUpdated --> valuation` becomes `DailyPricesUpdated` (ticket 06).
2. **Who publishes `ValuationLabelChanged`.** 08 writes it to the outbox when the stored label changes; 12 needs it only from the daily recalculation, net of a catch-up gap. Resolved by Grill Decision 10; 08 should not publish it from live reads.
3. **Limit-check owner.** 12's body puts the check in `notifications` on `PlanRecalculated`, which would make `notifications` read prices and plans. Moved to `withdrawal` with `LimitPriceReached` (Grill Decision 12).
4. **Sell-window presets.** 08 leaves the preset list open (its open question 7); 12 precomputes whatever list 08 fixes, read from one source.

## Acceptance criteria coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| After a daily price update, scores and labels are recalculated for every symbol, and the plan is recalculated | 01, 02, 04 |
| A label change creates one notification naming the symbol and the old → new label | 02 |
| Price ≥ the current month's limit price creates one notification per symbol per plan month | 05 |
| The first daily run of a month creates one "new plan month" notification | 04 |
| Results and accuracy for each symbol's suggested period are precomputed and served from the cache | 03 |
| Replaying events or rerunning a trading day creates no duplicates; catch-up doesn't flood notifications | 02, 04, 05, 06 |
| Handler failures end in a dead-letter notification | 06 |
| Daily-job metrics include the recalculation steps | 06 |
| The user manual describes the daily alerts | 06 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | What does `valuation` consume from the daily job? | Aggregate per-Symbol `PricesUpdated`; a per-run `DailyPricesUpdated` | `DailyPricesUpdated` per trading day with `is_latest` | Aggregating per-Symbol events needs to know when a run is complete and which day is the latest; the job knows both. Proposed, owner to confirm. |
| 2026-11-23 | plan | Where is the limit-price check? | `notifications` on `PlanRecalculated`; `withdrawal` publishing `LimitPriceReached` | `withdrawal` | It owns the plan and already reads prices through `marketdata`'s interface; `notifications` stays a mapper. Proposed, owner to confirm. |
| 2026-11-23 | plan | One ticket per module or per chain step? | Per module; per chain step with its notification | Per chain step | Each ticket is testable end to end from its trigger to the notification it raises. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |

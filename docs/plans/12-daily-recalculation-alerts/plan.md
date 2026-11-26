# Plan: 12 Daily recalculation and alerts

**Spec:** [docs/specs/12-daily-recalculation-alerts.md](../../specs/12-daily-recalculation-alerts.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

Each ticket after 01 is one step of the daily event chain, built end to end from the event it consumes to the notification it raises, and tested at seam 1 (the chain with a real database) and seam 2 (the pure decision rules). Grill Decisions 8–19 hold the rules the tickets share.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Daily chain from prices to labels, cache, plan and the three alerts, idempotent through catch-up, with metrics and docs | 1710 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | daily-prices-event | Daily chain harness and `DailyPricesUpdated` contract check (03 publishes it) | — | standard | | | 40 | M1 |
| 02 | label-change-alert | Daily label recalculation, net label change and its notification | 01 | complex | ✓ | ✓ | 480 | M1 |
| 03 | precompute-cache | Precompute the sell-window presets with accuracy, prune, rerun on settings change | 02 | standard | | | 350 | M1 |
| 04 | plan-month-alert | Daily plan recalculation and the "new plan month" notification | 03 | standard | ✓ | ✓ | 370 | M1 |
| 05 | limit-price-alert | Limit-price check on the latest day and its notification | 04 | standard | ✓ | | 270 | M1 |
| 06 | chain-metrics-docs | Catch-up and failure tests over the whole chain, step metrics, manual and ADR | 05 | standard | | | 200 | M1 |
| 07 | valuation-chain-tidy | Valuation chain tidy | — | standard |  |  | 120 | cleanup |
| 08 | settings-path-and-metrics | Settings rerun path and metrics | 07 | standard |  |  | 60 | cleanup |
| 09 | withdrawal-notifications-tidy | Withdrawal and notifications tidy | — | standard |  |  | 150 | cleanup |
| 10 | model-work-off-event-loop | Model work off the event loop | 08 | complex |  |  | 150 | cleanup |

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
| 2026-11-26 | 01 | PlanTrigger for the daily recalculation: plan 10 Contracts say prices-updated, spec 12 plan says daily with a trading day | daily with trading day\|prices-updated | daily with trading day (ticket 04 must settle it when it adds the withdrawal handler for ValuationsRecalculated) | Spec 12 plan and Grill Decision 1 recalculate every trading day of a catch-up, so the trigger needs the day; ticket 04 owns RecalculatePlan and PlanTrigger, 01 builds no production code. |
| 2026-11-26 | 01 | Doc-writer for the test-only harness task? | run\|skip | skip | Test support only; no user-facing, API or domain change; ticket 06 (chain metrics docs) documents the chain |
| 2026-11-26 | 02 | Where does the announced label live, given the label board deletes a row when a Symbol has no score (ADR 0048)? | nullable announced_label column on label_board, row still deleted on no score; separate announced-label table; make label nullable instead of deleting | nullable announced_label column on label_board; a dropped entry loses its announced label, so a label that comes back is a first label (silent) | The ticket says the label store gains it; additive and smallest; keeps GET /labels and current_labels unchanged; a no-score gap is rare and a silent reappearance is the safe side (no false alert). |
| 2026-11-26 | 02 | How does the daily recalculation coexist with the PricesUpdated label board refresh (spec 08)? | keep both subscriptions; replace PricesUpdated refresh with DailyPricesUpdated | keep both; only the DailyPricesUpdated handler announces, and its never-backwards guard plus the announced label make the order between them irrelevant | PricesUpdated also covers completed backfills (no trading day) and catch-up of Symbols priced before the board existed; announcements depend only on announced vs current label. |
| 2026-11-26 | 02 | How are many per-Symbol failures in one run reported? | one report per failing Symbol; one report per run (the first failure) | one report per handler call, the first failure, reference = its job run ID; the count is in the use case result | report_unhandled_error is throttled per fingerprint anyway, and one call per failing Symbol would repeat a query shape (N+1 detector). |
| 2026-11-26 | 02 | Should ValuationLabelChanged.old_label stay optional? | keep Optional; make it required | required | A first label is announced silently (Grill Decision 10), so every published change has an old label; no consumer existed before this ticket. |
| 2026-11-26 | 02 | How does notifications raise label notifications for a batch without N+1? | RaiseNotification per event with an existence check; batch insert with ON CONFLICT DO NOTHING | batch handler (subscribe_many): one symbol_summaries call and one INSERT ... ON CONFLICT DO NOTHING covering source event ID and dedup key (RaiseNotification.raise_all) | Reads and writes stay constant whatever the number of label changes in a pass; the unique indexes make the no-op atomic. |
| 2026-11-26 | 02 | Plan item: remove ValuationLabelChanged publication from live reads | nothing to remove; add a guard | nothing to remove | ADR 0048: spec 08 never published it (board refresh and live projections raise no events); the daily recalculation is now the only publisher. |
| 2026-11-26 | 02 | Announced label is deleted with the board row on a no-score day, so a returning label is announced silently (review 02-r1 P1) | separate valuation.label_announcement table \| accept as deviation from Grill Decision 10 | separate valuation.label_announcement table | Reviewer recommendation; matches spec (only the first label ever is silent); cheap before migration 0005 lands |
| 2026-11-26 | 02 | When a Symbol's label comes back equal to its announced label (after a no-score spell), does the announced price date move? | move it to the new price date; keep the date it was announced for | keep it: valuation.label_announcement changes only when the announced label changes | The row records when the owner was told (or the first label stored); rewriting it on every equal label would write every Symbol every day for no reader. |
| 2026-11-26 | 02 | How to read the label board without stale identity-map state (review S1)? | populate_existing on entity select; select plain columns | select plain columns for label_board and label_announcement in SqlLabelBoardRepository.get | Rows are never entities in the session, so no handler of a pass can see another's pre-save values; the chain tests did not go red on the old code because unreferenced entities leave the weak identity map, so an adapter test that holds loaded rows proves it. |
| 2026-11-26 | 03 | Does the precompute read the cache, and how does it avoid blocking requests? | Read then write per projection; write-only buffered batch; run in a thread | Write-only: one batched put_many and one prune statement; await sleep(0) after each projection | Per-projection reads/writes repeat a query shape past the N+1 threshold; the models share the async session so a thread is not simple. Cost: a settings rerun recomputes models whose parameters did not change. |
| 2026-11-26 | 03 | Dedup key for label notifications (review 02 P3) | symbol:date; symbol:date:new; symbol:date:old:new | label:<symbol>:<price date>:<old>:<new> | A settings rerun can change a label twice on one price date; only an identical transition (a redelivery) should dedup. |
| 2026-11-26 | 03 | Label dedup key swallows a third flip on one price date (review 03-r1 S1) | drop the dedup key for label notifications \| key unique per announcement | drop the dedup key for label notifications | Redelivery is already covered by the inbox and the source_event_id unique index; ValuationLabelChanged is published only in the transaction that moves the announced label, so a content key adds nothing and loses real changes |
| 2026-11-26 | 03 | Run a round-2 review for 12-03 fixes? | skip \| run | skip | Lean checks: fixes are small, prescribed by the review and each pinned by a failing-first test; no numerics, schema or platform change |
| 2026-11-26 | 04 | PlanTrigger for the daily recalculation (spec 10 Contracts say prices-updated) | daily with trading day\|prices-updated | daily, carrying the trading day as the plan's as-of day | Each trading day of a catch-up is planned as of that day (Grill Decision 1); a trigger without the day cannot say which. Settles the open item from task 01. |
| 2026-11-26 | 04 | Which ValuationsRecalculated does withdrawal act on? | all sources\|daily only | daily source only; settings-source events are ignored | ValuationSettingsChanged already recalculates the plan (trigger valuation-settings-changed) and the plan reads live valuations; acting on the rerun too only adds a second pass, and the announcement stays daily-only (Grill Decision 13). |
| 2026-11-26 | 04 | How many plan recalculations for a catch-up batch, given the plan reads live valuations? | one per trading day\|one per plan month of the batch | one per distinct plan month (last day of each, oldest first), skipped when the year's latest snapshot is of a later month | Days of one month give the same inputs fingerprint (ADR 0052), so per-day runs would store nothing and repeat query shapes past the N+1 threshold; the month guard keeps a late event from moving the plan backwards. Snapshots per catch-up are therefore one per month, not per day. |
| 2026-11-26 | 04 | Dedup design for the new-month alert | content key only\|announced-month state only\|both | last announced month stored in withdrawal (written with the event, same transaction; monotonic upsert) plus notification dedup key month:<YYYY-MM> | A rerun day or settings rerun finds the month announced and publishes nothing; a redelivery is stopped by the inbox and source_event_id; a genuine next month has a new key and a later month so is never swallowed. |
| 2026-11-26 | 04 | Lifetime snapshot refresh on PlanRecalculated per event | keep per-event\|batch per distinct year | batch handler, one refresh per distinct year | A catch-up storing a snapshot per month repeated the withdrawal_year read past the N+1 threshold; the refresh is latest-wins per year so batching changes nothing else. |
| 2026-11-26 | 04 | First announcement when nothing was announced yet | silent first month\|announce | announce | The ticket lists nothing announced as a new month and the target-set case needs it; Grill Decision 13. |
| 2026-11-26 | 04 | Month amount in the alert when the plan has a nothing-to-sell reason | plan amount\|none | none (text: nothing to sell this month) | A month with sales impossible (no eligible ETF, target reached) must not say sell ≈ amount. |
| 2026-11-26 | 05 | Which close does the limit check read, and how is a repeat day handled? | latest_prices (quote or close) \| the trading day's adjusted close via the batch series, publish only on hits and rely on the dedup key | the latest day's adjusted close via adjusted_close_series_batch over DateRange(day, day); LimitPriceReached published on every hit day, notifications dedup key limit:<symbol>:<YYYY-MM>; a close in another currency than the limit or no close that day is no hit | Spec D6 says daily adjusted close, not a live quote; the price date is exactly the trading day; one batch read; the key gives once per symbol per month while a redelivery is stopped by the inbox and source_event_id |
| 2026-11-26 | 05 | Squashed merge round puts docs under the implementer commit (role check) | accept \| split commits | accept | Standing merge-and-squash repair; docs passed the doc-writer check before the squash |
| 2026-11-26 | 06 | How do the notifications handlers get the job correlation ID for their metrics line, when their events carry none? | Add optional job_run_id to ValuationLabelChanged, PlanMonthStarted, LimitPriceReached; or log without correlation | Add job_run_id (default None) to the three events, set from the day's DailyPricesUpdated job run | Defaults keep stored outbox payloads valid; the line then carries the same ID as the valuation and withdrawal lines. |
| 2026-11-26 | 06 | Which correlation ID and day does a step line carry when a pass handles several trading days? | One line per day; one line per pass | One line per handler pass, with the newest day's job run ID and trading_day plus trading_days count | Handlers are batch calls (one per pass); per-day lines would not match the per-pass counts (cache written/pruned are per pass). |
| 2026-11-26 | 06 | How is a catch-up flip-and-back tested over real prices? | Assert no notification for the spiked Symbol; assert the net change | Assert one net notification per changed Symbol (the spike leaves the Symbol underpriced vs its own record high, the late flip is overpriced) | Intermediate days are not even recorded when the PricesUpdated refresh has already stored the latest label; only the net label vs announced counts. |
| 2026-11-26 | 06 | Run a round-2 review for 12-06 fixes? | skip \| run | skip | Lean checks: test-only fixes prescribed by review 06-r1, each mutation-checked (dedup keys removed -> rerun test fails; dip kept -> catch-up test fails); metrics field addition is tested |
| 2026-11-26 | 09 | n5: does the Tuesday-close change make the seam-1 retry test catch an entity-read (stale) board? | keep as is; add a mutation-proof; drop | Tuesday close changed between runs; entity-read regression is still not caught here (the entities are garbage-collected from the identity map, and the Tuesday day is skipped as older); the adapter test in tests/valuation/test_label_board_store.py remains the guard | Strengthening further needs valuation code or a held session, which this task may not touch |
| 2026-11-26 | 09 | n30: keep a fake for the portfolio in the real-reads whole-chain case? | real portfolio; fake portfolio | fake portfolio, real valuation API and stored closes | Real holdings need recorded transactions in the portfolio module; the finding concerns valuation -> plan limit -> stored close |
| 2026-11-26 | 09 | n15/n16 guard design | month compare outside lock; day compare inside RecalculatePlan under the year lock | RecalculatePlan.execute(not_before_latest=True) compares the day with the latest snapshot's plan_date after lock_year; port method latest_plan_month became latest_plan_date | Single read under the lock; day precision stops cut-off snapshots from late same-month events |
| 2026-11-26 | 09 | n18 month names | new helper; calendar.month_name | calendar.month_name replaces the MONTH_NAMES tuple in notifications events (English, texts are English) | Stdlib, no list to keep; behaviour tests unchanged |
| 2026-11-26 | 07 | n9: serve the consensus accuracy backtests from the cache on a hit with the default Consensus target source? | cache consensus accuracy; keep recomputing | Keep recomputing (no code change) | ADR 0047 says the consensus accuracy is never cached: weights and target source are not in the cache key, so a cached value would be wrong after a weights change. The backtests cost tens of ms (ADR 0047), and the daily precompute already caches each model's own accuracy. |
| 2026-11-26 | 07 | n1: how does the PricesUpdated refresh yield to the daily chain? | skip all events with a trading day; skip only Symbols that already have a board entry | Skip a Symbol whose PricesUpdated carries a trading_day (the daily job's) unless it has no board entry yet | Keeps spec 08 behaviour for backfill/import (no trading_day) and the ADR 0041 catch-up for a Symbol with no entry. Residual: a brand-new Symbol with no entry still gets its latest label from the refresh, so its earlier catch-up days are skipped as stale (counted once, not per day). |
| 2026-11-26 | 07 | Run a round-2 review for 12-07 fixes? | skip \| run | skip | Lean checks: fixes prescribed by review 07-r1 (S1 selection rule, S2 test, rename), each with a red-then-green test; one existing test given an extra day to keep its intent |
| 2026-11-26 | 08 | Settings handler name when moving to subscribe_many; is_latest on a settings-rerun notifications line | rename handler / keep name; omit is_latest / add is_latest to event / None for no run | Keep valuation.refresh_labels_on_settings_changed; is_latest None when job_run_id is None; valuation settings rerun logs its own chain_step (source=settings) | Renaming changes inbox identity and would replay delivered events; the event has no is_latest and a settings rerun has no daily run, so None is the honest value; drain already runs under query_budget so n12 needed only the direct miss assertion |
| 2026-11-26 | 10 | Thread or process executor for model work off the event loop, and where does the seam go? | thread pool behind an app.ports ComputeExecutor port; process pool behind the same port; asyncio.to_thread inline in each use case | ComputeExecutor port (app/ports/compute.py), ThreadComputeExecutor adapter (app/platform/compute.py, one 4-worker pool) plus InlineComputeExecutor test fake, injected from the composition root (app.state.compute) | Every model run seeds its own generator from its inputs (ADR 0045), so a worker thread gives identical results with no pickling of series/settings; monkeypatched model registries in tests keep working. Measured: loop stall during the whole daily chain 0.200 s -> 0.006 s; one 50,000-path Max/5Y projection 0.814 s -> 0.006 s. A process pool would add pickling and break test patching for no gain on a one-user app. |
| 2026-11-26 | 10 | n10: shorten the window in which a live request inserting the same projection cache key waits on the dispatcher's uncommitted row? | commit the cache write in its own short unit of work; leave it in the dispatcher transaction and record the measured wait | Leave it in the dispatcher transaction | The precompute writes the cache in one put_many at the end of the handler; measured put_many-to-commit window on the whole daily chain is 2.9 ms, and before put_many a live insert does not wait at all. A separate unit of work would split the handler's writes from the dispatcher's transaction (ADR 0018) for a few milliseconds. |
| 2026-11-26 | 10 | Which work goes to the compute executor? | only the models; the whole use case; the pure model block per projection / per day / per batch | One executor call per projection (models missing from the cache, consensus, target source, accuracy backtests), per label day (all its Symbols), per window-valuation batch, per GBM simulation and per longevity combined value series; cache reads/writes, board load/save, events and the unit of work stay on the loop | Keeps database work and the aggregate on the loop as the ticket requires, with few executor hops; the board's never-backwards filter runs on the loop before the day's batch is valued. |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| Spec 12 Grill Decision 14: record that the label notification dedup key was dropped (redelivery guarded by inbox and source_event_id) | docs/specs/12-*.md | review 12-03 S2; spec edits go through 12-99-close | 3 |  |  |
| Close task: amend ticket 04 acceptance 'one snapshot per trading day' in a catch-up to one per plan month (decision 18; fingerprint hashes the month) | docs/plans/12-daily-recalculation-alerts/issues/04-plan-month-alert.md | review 12-04 r1 | 3 |  |  |
| OWNER QUESTION: 'actionable' styling gives the good-news limit-price notification a red frame around an emerald icon (existing D03 behaviour) | frontend notifications kinds styling | review 12-05 r1 #4 | 10 |  |  |
| Close task (must fix): context-map diagram draws valuation-ValuationsRecalculated->notifications and withdrawal-PlanRecalculated->notifications edges nothing implements (lines 21, 22, 54); duplicated Lifetime snapshots bullet (58-59) | docs/context-map.md | milestone M1 review F1 | 8 |  |  |
| Close task (must fix): glossary says a label notification is raised once per Symbol and price date (dedup key dropped); add DailyPricesUpdated and ValuationsRecalculated entries | docs/GLOSSARY.md:50 | milestone M1 review F2 | 6 |  |  |
| ADR 0053 should record that RecalculateDailyPlan writes plan snapshots and the plan-month announcement in one command (deliberate exception to one command one aggregate); manual overstates 'recalculated for each day' in a catch-up | docs/adr/0053-daily-recalculation-chain.md; docs/manual/daily-chain.md | milestone M1 review F3, F6 | 6 |  |  |
| Read latest plan date only when not_before_latest is set (recalculate_plan.py:180); n30 test should assert the limit equals the real valuation high target (test_whole_chain.py:360); fix the misleading Tuesday comment and add a symbol_id filter to its UPDATE (test_label_change_alert.py:364) | withdrawal recalculate_plan.py; tests/daily_chain | review 12-09 r1 S1, P1, P2 | 20 |  |  |
| If DailyPricesUpdated is dead-lettered after PricesUpdated succeeded, Symbols with a board entry keep the previous day's label until the next run (PricesUpdated refresh now skips them on daily runs) | valuation refresh_valuation_labels.py | review 12-07 r1 S3, low | 10 |  |  |
| Settings path nits: handler comment implies exactly one rerun (failed batch falls back per event); no test that the batched rerun used the last save; withdrawal chain_step says is_latest true on a settings rerun with null correlation id; mixed pass logs is_latest from newest event only; docstring reflow; duplicated metrics.set fields | valuation/adapters/inbound/events.py:5-6,89-104; withdrawal/adapters/inbound/events.py:97-101; notifications events.py:196; test_precompute_cache.py:186-198 | review 12-08 r1 N1-N5 | 30 |  |  |
| Compute pool never shut down on app stop; latency test's slow fake sleeps instead of burning CPU (GIL contention unproven); projection history/bands still built on the loop | backend/src/app/platform/compute.py:25; tests/daily_chain/test_model_work_off_loop.py:150; valuation project_symbol.py:299 | review 12-10 r1 N2, N3, N5 | 30 |  |  |
| Close task (must fix): ADR 0048:41 says withdrawal acts on settings-source ValuationsRecalculated and may recalculate twice; ADR 0052, context map and code say it ignores that source | docs/adr/0048-label-board-and-who-announces-label-changes.md:41 | cleanup review D1 | 3 |  |  |
| Daily plan skipped when a user-triggered snapshot is later than a late catch-up day: manual should say so, or plan as of the later of the two days | withdrawal recalculate_plan.py:181; docs/manual | cleanup review P1 | 15 |  |  |
| calendar.month_name is locale-dependent; pin English names | notifications/adapters/inbound/events.py:149 | cleanup review S2 nit | 5 |  |  |

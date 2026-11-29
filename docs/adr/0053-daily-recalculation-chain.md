# 0053. Daily recalculation chain: per-day trigger, net-change catch-up, dedup keys, step metrics

- **Status:** accepted
- **Date:** 2026-11-26

## Context

Spec 12 reacts to the daily price job: recalculate labels, precompute the projection cache, recalculate the Withdrawal plan and raise alerts, across Market Data, Valuation, Withdrawal and Notifications. A catch-up after a gap must not flood the owner, reruns and redeliveries must not double anything, and the whole run must be observable (A7, A14). Related: [0022](0022-transactional-outbox-for-domain-events.md), [0028](0028-daily-price-job.md), [0048](0048-label-board-and-who-announces-label-changes.md), [0052](0052-plan-snapshots-deduplicated-by-inputs-fingerprint.md).

## Decision

**One trigger per trading day.** Market Data publishes `DailyPricesUpdated` per succeeded trading day (day, Symbol IDs, `is_latest`, job run ID). `is_latest` is true only for the newest day of a catch-up and is carried down the chain (`ValuationsRecalculated`, then the alert events). Every day is recalculated in order; alerts and the projection precompute run on the latest day only.

**Net-change catch-up.** A label alert compares the announced label (stored before the gap) with the label on the latest day, so A-B-A raises nothing and A-B-C raises A to C. The new plan month is announced once, naming the latest month. The limit check runs on the latest day only.

**Dedup keys.** Redelivery is stopped by the inbox and the unique `source_event_id`. Effects of different events for the same fact (a rerun day) are stopped by: no key for label changes (the announced label makes a repeat a no-op; a key swallowed real changes, ADR 0048), `month:<YYYY-MM>` for a new plan month, `limit:<symbol>:<YYYY-MM>` for a limit hit (the limit value is not in the key). Plan snapshots dedupe by inputs fingerprint (ADR 0052).

**Step metrics.** Each chain step (`valuation`, `withdrawal`, `notifications` handlers) logs one `chain_step` line per handler pass through `app.platform.step_metrics`, called only from inbound adapters (application code returns plain result types). Fields: step, `correlation_id` (the daily job run ID), `duration_ms`, `trading_day`, `is_latest`, counts. Fields are counts, flags, dates and names; never a money value (Grill Decision 17). The line is written on success only; failures are logged by the dispatcher. A pass over several days writes one line with the newest day and a `trading_days` count. To give the notifications step the job run ID, `ValuationLabelChanged`, `PlanMonthStarted` and `LimitPriceReached` gained an optional `job_run_id` (default `None`). The notifications line carries `trading_day` only where its event has a day (label change, limit); a new plan month has none. `cache_entries_written` counts rows actually inserted (the cache ignores existing keys), so a rerun reports 0.

## Consequences

- The daily run is followed by one correlation ID across four modules, and its total duration is the sum of the step durations.
- A failed step keeps the earlier steps' commits; the dead letter raises a notification (ADR 0022).
- Whole-chain tests at seam 1 (`backend/tests/daily_chain/test_whole_chain.py`) prove rerun, redelivery, catch-up, failure and the metrics fields under the N+1 detector.
- Manual: [daily-chain](../manual/daily-chain.md).

## Update 2026-11-26 (spec 12 ticket 08): settings reruns and the notifications `is_latest`

A Valuation settings rerun logs a valuation `chain_step` line with `correlation_id` null, `source` "settings" and `settings_events` (the number of settings events in the pass), plus the usual counts. The notifications line carries `is_latest` true only for events that come from a daily job run, and null otherwise (for example a label change caused by a settings rerun).

## Update 2026-11-26 (spec 12 ticket 10): model work off the event loop

Model work in the chain runs in a compute executor, off the event loop, so requests stay responsive during the daily chain. See [ADR 0054](0054-pure-model-work-runs-in-a-compute-executor.md).

## Update 2026-11-26 (close of spec 12): one command, two aggregates

`RecalculateDailyPlan` stores the plan snapshots and records the plan-month announcement in one command and one unit of work. This is a deliberate exception to "one command changes one aggregate": the announced month must move in the same transaction as the snapshot that starts it, or a failure between the two would announce a month twice or never. (aligned at close)

## Update 2026-11-28 (spec 13 ticket 12): the notifications chain-step line is a pass-level rule

The notifications `chain_step` line describes the whole handler pass, not only its newest event. `job_run_id` (the line's correlation ID) comes from the newest event in the pass that has one. `is_latest` is true if any event in the pass belongs to a daily run, and null otherwise: a pass of settings-rerun events alone logs `is_latest` as null and a null correlation ID. The valuation settings rerun line carries no `is_latest` (only `source` "settings", `settings_events` and the counts). Withdrawal logs no step line for settings-source events.

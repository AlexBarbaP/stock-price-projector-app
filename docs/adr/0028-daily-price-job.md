# 0028. Daily price job: trading days, catch-up and idempotency

- **Status:** accepted
- **Date:** 2026-11-24 (updated 2026-11-24, task 03-14)

## Context

Spec 03 needs the stored prices to follow the market every day, including days the app was not running, without storing a day twice or publishing its events twice. Spec 12 recalculates on `DailyPricesUpdated`, so a duplicate or premature event is costly. The provider call must stay outside any database transaction (ADR 0027). Task 07 built the job; the scheduler that runs it (cron at `job_time`, a catch-up at startup, rescheduling when the job time changes) is task 13 (ADR 0030; built after this ADR).

## Decision

**Trading calendar.** The pure `TradingCalendar` treats every weekday in Europe/Amsterdam as a Trading day; public holidays are not modelled, and a weekday with no bar is simply skipped. The newest Trading day due is the latest weekday whose `job_time` has passed. `due_trading_days` returns the weekdays after the last succeeded day up to that day, oldest first; with no earlier success only the newest due day is owed.

**One Job run per (job, trading day).** `marketdata.job_run` (migration `0005`) has a unique key on `job` and `trading_day`. The repository writes with a guarded upsert: a failed row is replaced by a retry, and a row that already `succeeded` is never replaced. `add` returns `False` in that case; the use case then rolls the day's transaction back, publishes nothing for it, logs, and stops the catch-up. A day that succeeded elsewhere (for example an overlapping startup run and cron run) is therefore never redone and never announced twice.

**Catch-up.** `UpdateDailyPrices` first resumes unfinished Backfills, then reads the due days. The first run of a catch-up makes one history request per Symbol, from its last stored day + 1, and none for a Symbol already current. Bars are bounded to the newest due day, because a bar for a later day may be unfinished and the "already current" skip would make it permanent. Later due days need no provider call. Each due day then runs in its own transaction, oldest first: the first day stores the bars, every day writes its `job_run` and publishes its events. A Symbol removed during the fetch gets no rows and no events.

**No provider call in a transaction.** Reading what is due, the fetch, and each day's write are separate steps (ADR 0027).

**Events per day.** `PricesUpdated` (with `trading_day`) for each Symbol updated, one `DailyPricesUpdated` (`trading_day`, `symbol_ids`, `is_latest` true only for the newest day, `job_run_id`) for every succeeded run, and one `PriceUpdateFailed` with scope `job_run` when any failed. They go out in the day's transaction through `EventPublisher.publish_all` (one outbox statement, which keeps the N+1 budget); the port gained that method (ADR 0022 update).

**Failure rule.** A run fails only when every Symbol failed; a partial failure still succeeds and the failed Symbols catch up at the next run. A weekday with no bar succeeds with zero updated and still publishes `DailyPricesUpdated`, with `symbol_ids` empty (updated 2026-11-24, task 03-14): the contract is one per succeeded trading-day run, so the newest day of a catch-up always carries `is_latest`. A failed run publishes none. A failed day stops the catch-up and is retried at the next start. One provider outage stops further provider calls; the remaining Symbols count as failed.

**Entry point.** `run_daily_prices(app, provider)` in `adapters/inbound/daily_job.py` runs under one job correlation ID inside `reporting_unhandled_errors` (ADR 0025): the error is reported and then re-raised, so the scheduler must catch it to keep going. Each run logs duration, Symbols updated, Symbols failed and provider calls, never prices.

## Consequences

- Restarting the app, or overlapping runs, cannot store or announce a succeeded day twice; the database enforces it.
- A Symbol added during trading hours does not keep a partial bar, from this job or from Backfill. Backfill is capped at the latest due Trading day, the same bound as the daily job (`TradingCalendar.latest_due_day` with the settings job time, shared helper `price.bars_through`); if nothing is left after the cap it fails with `no_history`, and the next daily run fetches the later days (updated 2026-11-24, task 03-14).
- Downstream consumers (spec 12) can rely on one `DailyPricesUpdated` per succeeded day, and must accept an empty `symbol_ids`.
- The scheduler (ADR 0030) catches the re-raised error, calls `run_daily_prices` at `job_time` and at startup, and reschedules on a job-time change.
- A weekday holiday records a succeeded run with nothing updated; a holiday calendar would need a later decision.

## Update (2026-11-25)

`JobRun.job` is now a constructor argument (the caller passes `JOB_DAILY_PRICES`) instead of a fixed value. A failed day that is retried at the next start gets a new `job_run` id, so the id on `DailyPricesUpdated` belongs to the run that succeeded. A fetch failure is announced once per run, on the first catch-up day. Budget and breaker refusals travel in `PriceUpdateFailed.reason` as `budget_exhausted` or `circuit_open` (the `FailureReason` enum was extended), not as `provider_unavailable`.

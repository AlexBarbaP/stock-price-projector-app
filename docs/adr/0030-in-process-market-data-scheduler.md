# 0030. In-process scheduler for market data jobs (APScheduler 3.x)

- **Status:** accepted
- **Date:** 2026-11-24

## Context

Spec 03 (decision 16) needs the daily price job to run at `job_time`, a catch-up at startup, a Backfill after each added Symbol, and a move of the daily job when the job time changes. The app is one process on the owner's laptop and sleeps with it. ADR 0028 left the scheduler to task 13 and said it must catch the error `run_daily_prices` re-raises.

## Decision

`MarketDataScheduler` (`marketdata/adapters/inbound/scheduler.py`) wraps APScheduler 3.x's `AsyncIOScheduler` (timezone Europe/Amsterdam). The app lifespan starts and stops it, only when `MARKETDATA_SCHEDULER_ENABLED` is true (default true; false in tests) and a market data provider is configured. It is an inbound adapter: use cases stay unaware of it. No external worker, no job store: jobs are rebuilt at every start from the Market data settings.

- **Daily job:** a cron job at `job_time`, `coalesce`, one instance, misfire grace of 24 hours so a run missed while the laptop slept still happens.
- **Startup run:** the same `run_daily_prices`, which first resumes `pending`, `backfilling` and `failed` Backfills and then catches up (ADR 0028).
- **Backfill on `SymbolAdded`:** a marketdata event handler (`adapters/inbound/events.py`, subscription `marketdata.backfill_on_symbol_added`) queues a one-off job. It runs after the add committed. Queueing is not transactional: a redelivered event runs a second backfill that skips or re-runs harmlessly.
- **Job-time change:** `PUT /settings/market-data` reschedules the cron job from a background task, after the request's transaction commits, so a rolled-back change never moves the job.
- **One backfill per Symbol at a time:** one `InFlightBackfills` set, shared by the startup run, the event jobs and the daily run's resume; a second attempt skips.
- **Errors:** each job runs inside `reporting_unhandled_errors` (ADR 0025) and catches the re-raise, so one failure never stops the scheduler.

## Consequences

- Nothing runs while the app is off; the startup catch-up covers missed days. Jobs are lost on restart but rebuilt from the database.
- Tests run with the scheduler off and turn it on explicitly.
- APScheduler 3.x has no type stubs: its imports carry narrow pyright ignores. A move to 4.x or a separate worker needs a new ADR.
- Scheduler state is in memory, so it works for a single API process only.

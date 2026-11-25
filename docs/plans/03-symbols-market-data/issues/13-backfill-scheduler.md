# 13 Backfill scheduler wiring (split from 05)

Split from ticket 05 (`docs/plans/03-symbols-market-data/issues/05-price-history-backfill.md`) because installing `apscheduler` (spec Grill Decision 17) was refused by auto mode; the owner parked dependency installs.

## Acceptance criteria

- `apscheduler` (3.x, `AsyncIOScheduler`) added as a runtime dependency.
- Setting `MARKETDATA_SCHEDULER_ENABLED` (default true, off in tests); the scheduler starts and stops in the app lifespan.
- `AddSymbol` queues a one-off backfill job running `BackfillPriceHistory` with `SqlBackfillUnits(session_factory, app.state.dispatcher.wake)`.
- At startup, `pending`, `backfilling` and `failed` backfills are resumed.
- Each job runs inside `reporting_unhandled_errors(app.state.error_reporter, ...)`; a test shows an exception is reported through the notifications API and the scheduler keeps running; the app starts and stops cleanly with the scheduler on.
- `make check` passes.

## Added from ticket 07 (daily price job)

- Schedule the daily price job (built as a use case in ticket 07) as a cron job at the `job_time` from Market data settings (Europe/Amsterdam; `tzdata` if needed), wrapped in `reporting_unhandled_errors`.
- Changing the job time through `PUT /settings/market-data` reschedules the cron job.
- Missed runs at startup follow ticket 07's catch-up rule.

## Seams found at the M1 review (`.backlog/03/reviews/M1.md`)

- One shared `MarketDataProvider` instance on `app.state`, used by HTTP and the jobs (ticket 08's breaker needs one instance).
- Rescheduling on a job-time change runs after `UpdateMarketDataSettings` commits.
- Queue the backfill after `AddSymbol` commits, e.g. by subscribing to `SymbolAdded`.
- Startup resumes backfills and runs the catch-up: make two backfills of one Symbol unable to run at once (or let the later one skip), so the daily run doesn't crash.
- Add `tzdata` for the slim runtime image.

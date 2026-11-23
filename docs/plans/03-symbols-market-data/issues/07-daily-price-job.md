# 07: Daily job: scheduler, trading days, catch-up, job runs, metrics, events

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** The pure `TradingCalendar` (weekdays in Europe/Amsterdam; `due_trading_days` oldest first, up to the latest weekday whose job time has passed), the `job_run` table and `JobRunRepository`, and `UpdateDailyPrices`: for each due trading day, oldest first, one run with its own `job_run` row; the first run of a catch-up makes one history request per Symbol from its last stored date + 1 and stores all bars, later runs need no provider call; a day with no bar is skipped. Per trading-day run it publishes `PricesUpdated` per Symbol updated, one `DailyPricesUpdated` (`trading_day`, `symbol_ids`, `is_latest` true only for the newest day, `job_run_id`) and, when Symbols failed, one `PriceUpdateFailed` (scope `job_run`). It also resumes unfinished backfills. A scheduler inbound adapter adds a cron job at the configured time (Europe/Amsterdam) and a catch-up run at startup, and reschedules when `UpdateMarketDataSettings` changes the job time. Each run logs duration, Symbols updated, Symbols failed and provider calls used, with a job correlation ID and no prices. Runs execute inside `reporting_unhandled_errors` from `app.platform` (spec 02).

**Blocked by:** 05

**Status:** open

- [ ] Unit tests for `TradingCalendar`: weekends excluded; a Monday-morning start after a Friday miss returns Friday only; before 18:30 today isn't due; a week's absence returns five days oldest first.
- [ ] Use-case tests (fake provider, fixed Clock): a `succeeded` day is skipped (idempotent across restarts); a failed run is retried at the next start; a partial failure still succeeds and the failed Symbol catches up next run; a no-bar weekday is skipped without error.
- [ ] Catch-up of three days publishes three `DailyPricesUpdated` oldest first, `is_latest` only on the last, and makes one provider call per Symbol in total.
- [ ] Event-flow test: `DailyPricesUpdated`, `PricesUpdated` and `PriceUpdateFailed` land in the outbox in the same transaction as the run's writes.
- [ ] Metrics are logged as structured JSON (duration, updated, failed, provider calls) with the job correlation ID; a log test proves no price or amount appears.
- [ ] A test proves a changed job time (through `UpdateMarketDataSettings`) reschedules the cron job (scheduler adapter with a test double).
- [ ] Job-run reads and price writes use a constant number of queries per run regardless of Symbol count (`query_budget`).
- [ ] Every scheduler job in this ticket runs inside `reporting_unhandled_errors`; a test proves an exception in a job is reported through `NotificationsApi.report_unhandled_error` (fake) and doesn't stop the scheduler.
- [ ] Doc-writer: ADR "Daily price job: trading days, catch-up and idempotency"; context map updated with `PricesUpdated` and `DailyPricesUpdated`; manual entry on the daily update.

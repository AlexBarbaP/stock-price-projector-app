# 17 Daily job, backfill and marketdata backend tidy (cleanup)

Leftovers from `.backlog/03/leftovers.jsonl` (n = item number). Read each item there for its full text.

## Acceptance criteria

- Backfill: fetch is bounded to the last completed trading day, so no partial bar is stored (n9, n11). Range clamping is tested; the PriceStore docstring matches the chunking (n4). A real-Postgres two-session test covers backfill vs RemoveSymbol locking (n5). `InFlightBackfills` is required everywhere (n19, n37). A redelivered `SymbolAdded` does not re-backfill a complete Symbol (n38).
- Daily job: run metrics count resumed backfill calls, and the resumed-vs-queued race is guarded (n10). The retried-day job_run id is noted in ADR 0028 through the doc step, and the hard-coded JobRun.job is removed (n12). Catch-up does not repeat the same failure per day, and there is no full-history fetch for incomplete backfills (n13). The refusal reason (budget/breaker) is kept at the job catch sites (n63).
- Scheduler: shutdown waits for running jobs before the engine is disposed (n20, n39). The reschedule test covers a rolled-back settings update (n21). The dispatcher/scheduler start-order gap is closed or documented (n22). `MARKETDATA_SCHEDULER_ENABLED` is in `.env.example` (n41).
- Quotes: the provider call moves out of the DB transaction, and only fresh quotes are upserted (n6). A close counts as of its exchange close, not midnight UTC (n7). Quote currency is checked as EUR, and refresh commands use the reader port (n8).
- Small: a shared cursor helper in platform (n1). The POST /symbols 422 schema types `errors` (n2). The search tuple is named and the test fake is typed without cast (n3).
- `make check` green. No financial values in logs.

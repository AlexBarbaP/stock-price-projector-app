# 09 Batch handler calls in the dispatcher (cleanup)

Leftover 12 from `python3 scripts/backlog_report.py leftovers 02`. ADR 0022. Must be settled before spec 07, whose handlers process many events per pass.

## Acceptance criteria

- A subscriber can handle a batch of events of one type in one call (for example an optional `handle_many` on the subscription, falling back to per-event `handle`), so a handler can load what it needs with one IN-list query.
- Per-event outcomes (handled, retry, dead letter) stay as today: a failing event in a batch does not mark the others failed (savepoint per event or a documented equivalent).
- A test with a batch handler and the N+1 detector on shows a constant number of query shapes for 10+ events.
- ADR 0022 gets an Update describing the batch contract (doc step).
- `make check` passes.

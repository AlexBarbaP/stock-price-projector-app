# 06 New subscriptions catch up on events already dispatched (M1 fix-forward)

From milestone review `.backlog/07/reviews/M1.md` B1. This task is complex.

The dispatcher (`backend/src/app/platform/events/dispatcher.py`, `_expand`) creates deliveries only for outbox rows that have not been dispatched yet, and only for the subscriptions that exist at that moment. A subscription added later never sees older events. Taxation's holdings projection (07-01) therefore misses every Portfolio transaction recorded before it shipped, and the Box 3 estimate is silently wrong on a real database. Withdrawal (spec 10) will run into the same thing.

## Acceptance criteria

- When the app starts, or the dispatcher runs, a subscription that has never received deliveries gets deliveries for every existing outbox event of the types it subscribes to, in outbox order. Its inbox and the handler's own idempotency stay the guard against duplicates.
- Outbox rows are never purged today; the solution relies on that and says so. If purging is ever added, catch-up must not silently skip events: either refuse or record what was lost.
- A real-Postgres test: Portfolio transactions (record, edit, delete, import) are written before Taxation's subscriptions are registered. After start-up, Taxation's holdings projection equals Portfolio's holdings, and `GET /api/v1/box3/estimates/{year}` reflects them.
- Catch-up is batched: the N+1 detector stays clean for a few thousand old events, and start-up is not blocked for long. Run catch-up in the background if needed.
- Existing subscriptions are unaffected: no redelivery of events they already handled.
- An ADR that amends ADR 0022, written in the doc step.
- `make check` green.

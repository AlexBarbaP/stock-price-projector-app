# 02: In-process dispatcher: subscriptions, inbox, retry, dead letter, wake-up and poll

**Spec:** docs/specs/02-domain-events-notifications.md (Grill Decisions override the body)
**Plan:** docs/plans/02-domain-events-notifications/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** One dispatcher in the API process delivers every committed outbox event to each subscribed handler, at least once. For each (event, handler) it inserts the inbox row and runs the handler in one transaction in the subscriber's schema, so a redelivery is a no-op. It then marks the delivery done in the publisher's `outbox_delivery`. A failing handler is retried after 1 s, 2 s, 4 s … (capped at 5 min); after the fifth failure the delivery is dead-lettered, and `EventDeadLettered` is written to the publisher's outbox in the same transaction. The dispatcher wakes after a commit that wrote events and polls every 5 s; events committed before a crash are delivered after restart.

**Blocked by:** 01

**Status:** open

- [ ] `retry.py`: pure `next_attempt_delay(attempt, base, cap)` and `is_dead(attempts, max_attempts)`
- [ ] `Dispatcher` with `run_once()` (expand new outbox rows into `outbox_delivery` rows for the current subscriptions; process due deliveries in batches with set-based queries; return a `DispatchReport` of delivered, retried, dead-lettered), `start()`/`stop()` (an asyncio task: wait on the wake event or the poll interval) and `wake()`
- [ ] Inbox handling owned by the dispatcher (Grill Decision 9): `INSERT … ON CONFLICT DO NOTHING` on `inbox`, then the handler with a `HandlerContext` bound to the same subscriber transaction; a conflict skips the handler and still marks the delivery done
- [ ] Dead letter (Grill Decision 10): mark `dead`, publish `EventDeadLettered` to the same outbox in the same transaction; a dead `EventDeadLettered` is only logged at error level
- [ ] A handler exception is caught per delivery; one failing handler does not block others; `last_error_kind` stores the class name only; full details go to the log with the event ID and handler name, never the payload
- [ ] `Settings` values from the shared contract; `app_factory` builds the dispatcher from the collected publishers and subscriptions and starts/stops it in the lifespan when `events_dispatcher_enabled`; the after-commit signal from ticket 01 calls `wake()`
- [ ] Metrics log line per run with work done (`events.dispatch` with delivered, retried, dead_lettered counts) (A14)
- [ ] Tests, unit: the retry schedule 1, 2, 4, 8 s, cap at 300 s; dead after attempt 5
- [ ] Tests, seam 1 (real Postgres, throwaway publisher and subscriber schemas, `FixedClock`): a committed event is delivered once; a rolled-back one never; an event committed while no dispatcher runs is delivered by a fresh dispatcher (crash between commit and dispatch); a handler failing twice then succeeding is delivered on attempt 3 only after its backoff has passed; an always-failing handler is dead after 5 attempts and an `EventDeadLettered` row exists; a crash after the handler commits but before the delivery is marked (simulated) does not repeat the effect
- [ ] Property test (Hypothesis): for any sequence of duplicate deliveries of a set of events, the subscriber's state equals that of single delivery
- [ ] N+1: `run_once()` over 20 events and 2 handlers stays within `query_budget()`
- [ ] Doc-writer: glossary entry **Dead letter**; ADR "Transactional outbox and in-process dispatcher" (per-module tables, one dispatcher, inbox in the subscriber's transaction, retry policy, dead letter, wake-up plus poll, why `app/ports` and not the shared kernel)

# 0022. Transactional outbox for domain events

- **Status:** accepted
- **Date:** 2026-11-23
- **Amended by:** [0041](0041-opt-in-catch-up-for-new-subscriptions.md) (opt-in catch-up for new subscriptions)

## Context

Modules react to each other through domain events, not direct calls (ADR 0001). A use case that changes an aggregate and then publishes an event must not publish an event for a change that rolled back, and must not lose an event for one that committed. Each module has its own schema and no cross-schema queries (ADR 0005). Spec 02 and its plan (ticket 01) set the contract.

## Decision

Publishing writes to a transactional outbox. `OutboxEventPublisher(session, schema)` (`app/platform/events/outbox.py`) implements the `EventPublisher` port (`app/ports/events.py`, application level). It serialises the event's Pydantic payload to JSONB and inserts a row into `<schema>.outbox` through the use case's own session, so the row commits or rolls back with the aggregate change. An event-type registry maps the `event_type` string to its class and refuses duplicate names. A `DomainEvent` subclass must define its own non-empty `event_type`.

Event tables (`outbox`, `outbox_delivery`, `inbox`) are defined once in `event_tables(metadata)`. A module adds them in its own Alembic revision with `create_event_tables(schema)` and removes them with `drop_event_tables(schema)`; the module template is unchanged, so no existing migration chain gains a revision. Both helpers take an optional `bind` connection, defaulting to the Alembic connection, so tests can build a throwaway schema from the same definition.

The dispatcher needs a wake-up after events commit. The publisher takes an optional `on_commit` callback (default no-op). It registers session listeners that call it once after a commit that wrote events; a rollback drops it. The listeners act only on the outermost transaction: a savepoint release or rollback (`session.in_nested_transaction()`) neither fires nor drops the wake-up, because the row is not committed until the outer transaction commits. No process-wide signal is used.

## Consequences

- An event is stored if and only if its change commits; delivery is at least once and handled by the dispatcher (see "Dispatcher").
- A module adopting events needs one migration calling `create_event_tables`; publishing without the tables fails.
- Payloads hold IDs and enums only and are never logged.
- Use cases that mix publishing with repositories using savepoints still wake the dispatcher only after the real commit.
- Every concrete `DomainEvent` subclass defines its own `event_type`; an abstract event base opts out with `abstract=True` (see "Update (2026-11-24)").
- The dispatcher design is described below (ticket 02).

## Dispatcher

One `Dispatcher` (`app/platform/events/dispatcher.py`) runs in the API process and delivers every committed outbox event to each subscribed handler, at least once.

**Flow.** `run_once()` first expands new outbox rows into `outbox_delivery` rows, one per current subscription for the event type, then processes due deliveries. Both steps use set-based queries in batches of 100 per publisher per pass, so a pass stays within the N+1 budget. It returns a `DispatchReport` (delivered, retried, dead-lettered) and logs an `events.dispatch` line only for passes that did work. `start()` runs an asyncio task that waits for the wake event or the poll interval and repeats passes while work was done; `stop()` ends it. Events committed before a crash are found by the first pass after restart.

**Inbox and idempotency.** The dispatcher owns the inbox, not the handlers. For each (event, handler) it inserts a row into the subscriber's `inbox` with `INSERT ... ON CONFLICT DO NOTHING` in the same transaction that runs the handler, so the inbox row and the handler's effect commit together. A conflict means the handler already ran: it is skipped and the delivery is still marked done. A crash after the handler commits but before the delivery is marked therefore does not repeat the effect.

**Retry and dead letter.** A failing handler is caught per delivery and does not block others. The delivery stays `pending` with `attempts + 1` and a `next_attempt_at` of 1 s, 2 s, 4 s and so on, capped at 5 min (`retry.py`: `next_attempt_delay`, `is_dead`). After the fifth failed attempt the delivery is marked `dead` and `EventDeadLettered` is written to the publisher's outbox in the same transaction (its ID comes from the `IdGenerator` port). A dead `EventDeadLettered` is only logged at error level, which ends the chain. `last_error_kind` stores the exception class name only; the log carries the event ID and handler name, never the payload.

**One transaction per subscriber module, a savepoint per handler.** A transaction per delivery would repeat the inbox insert for every delivery (an N+1). Instead each pass opens one transaction per subscriber module, inserts all its inbox rows with one statement, runs each newly inboxed handler call in its own savepoint, and deletes the inbox rows of failed calls with one statement before committing. A failing handler rolls back only its savepoint. Outcomes are then recorded per publisher with one guarded `UPDATE ... FROM (VALUES ...)` on `outbox_delivery` that only touches deliveries still `pending` at the `attempts` value collected at the start of the pass. Attempts are counted and dead letters written only for rows returned by `RETURNING`, so a second dispatcher records nothing for a delivery already settled (updated 2026-11-24, task 02-08). Expanding outbox rows into deliveries counts as work, so a pass that only expanded repeats. Retry backoff is measured from the failure time, not from the time the batch was collected (updated 2026-11-24, task 02-08). The N+1 detector does not count `SAVEPOINT`, `RELEASE SAVEPOINT` and `ROLLBACK TO SAVEPOINT` statements, because SQLAlchemy restarts savepoint numbering per transaction and the per-handler savepoints would otherwise look like a repeated shape; data queries are still counted. Trade-off: if the subscriber transaction's commit itself fails (for example a deferred constraint or a serialization failure), the dispatcher counts a failed attempt against every delivery in that batch, including ones that had succeeded or were inbox conflicts. After five such passes healthy deliveries could be dead-lettered by one bad handler. This was accepted because commit-time failures are rare and the inbox keeps effects exactly-once either way.

**Handlers must never commit or roll back.** All handlers of one batch share the `HandlerContext` session. A handler that calls `ctx.session.commit()` or `rollback()` would commit or discard the pre-inserted inbox rows of handlers that have not run yet, and a crash afterwards would lose their effects (at-most-once). Transactions belong to the dispatcher; handlers, like use cases, only add changes to the session.

**Concurrent dispatchers (updated 2026-11-24, task 02-08).** The intended design is still one dispatcher in one process, and an `asyncio.Lock` serialises passes within an instance. A second dispatcher (another process, or a CLI or script instance) is now tolerated for outcomes: the guarded outcome UPDATE (`status = 'pending' AND attempts = :collected`) lets only the first writer settle a delivery, and the loser neither counts an attempt nor dead-letters. Collection still takes no row lock, so two dispatchers may both run the handler for the same delivery; the inbox prevents a double effect. `FOR UPDATE SKIP LOCKED` is the route if that duplicate work ever matters.

**Batch handlers (2026-11-24, task 02-09).** `subscribe_many(event_type, handler_name, module, handle_many)` builds a typed batch subscription: the type checker verifies `handle_many` against `event_type`, and the subscription's per-event `handle` is a wrapper that calls `handle_many` with one event. The dispatcher gives one batch subscription all its newly inboxed, loadable deliveries of a pass in one call, inside one savepoint, at the position of its first delivery in delivery order. If the batch call raises, the savepoint rolls back and each event runs alone through the per-event path in its own savepoint, so outcomes (handled, retry, dead letter) stay per event; the events that were rolled back run twice. A payload that fails to load gets its own failed outcome and is left out of the batch. With fewer than two loadable events the batch call is skipped: one event runs once through the per-event path, none means no call. The success path lets a handler load what it needs with one IN-list query, so it is N+1-free; the fallback path runs per event and is not. Handlers must not depend on the order of calls across subscriptions within a pass, because a batch call is placed at its first delivery. Known cost: a recurring poison event makes its batch partners run twice on every pass in which it is batched with them.

**Settings and wiring.** `Settings` holds `events_dispatcher_enabled` (default true; tests turn it off and call `run_once()`), `events_max_attempts` (5), `events_backoff_base_seconds` (1), `events_backoff_cap_seconds` (300) and `events_poll_interval_seconds` (5). `create_app` builds the dispatcher as `app.state.dispatcher` from `collected_event_publishers()` and `collected_event_subscriptions()` (explicit lists, empty until a module adds itself; `create_app` also takes `event_publishers` and `event_subscriptions` overrides for tests), and starts and stops it in the lifespan when enabled. A module builds its publisher with `OutboxEventPublisher(session, schema, on_commit=app.state.dispatcher.wake)`, so a commit that wrote events wakes the dispatcher at once, and the 5 s poll covers anything missed.

## Update (2026-11-24)

Task 02-10 tightened the typing of the event port. The outbox and dispatcher design above is unchanged.

- **Typed subscriptions.** A module builds each subscription with the generic factory `subscribe(event_type, handler_name, module, handle)` (`app/ports/events.py`). Pyright then checks that `handle` accepts the event class. A bare `Subscription(...)` placed in a `list[Subscription[Any]]` is not checked, so modules use the factory.
- **Aware timestamps.** `DomainEvent.occurred_at` is an aware `datetime`; a naive value is refused.
- **Abstract event bases.** An abstract base opts out of the own-`event_type` rule with `abstract=True` in the class statement. Concrete subclasses still must define a non-empty, unique `event_type`.
- **`HandlerContext.session` is adapter-facing.** Handlers are inbound adapters (for example `app/notifications/adapters/inbound/events.py`). Domain and application code never use the session. The rule that handlers never commit or roll back still applies.
- **Publisher list guard.** A test keeps `collected_event_publishers()` equal to the set of modules whose migrations create event tables, so a module that adopts events cannot be left out of the dispatcher.
- **`publish_all` on the port (task 03-07).** `EventPublisher` now declares `publish_all(events)` beside `publish`: one outbox insert for a batch, a no-op when empty, same session and transaction. `OutboxEventPublisher` already had it; `publish` delegates to it.

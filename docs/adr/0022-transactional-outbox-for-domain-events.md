# 0022. Transactional outbox for domain events

- **Status:** accepted
- **Date:** 2026-11-23

## Context

Modules react to each other through domain events, not direct calls (ADR 0001). A use case that changes an aggregate and then publishes an event must not publish an event for a change that rolled back, and must not lose an event for one that committed. Each module has its own schema and no cross-schema queries (ADR 0005). Spec 02 and its plan (ticket 01) set the contract.

## Decision

Publishing writes to a transactional outbox. `OutboxEventPublisher(session, schema)` (`app/platform/events/outbox.py`) implements the `EventPublisher` port (`app/ports/events.py`, application level). It serialises the event's Pydantic payload to JSONB and inserts a row into `<schema>.outbox` through the use case's own session, so the row commits or rolls back with the aggregate change. An event-type registry maps the `event_type` string to its class and refuses duplicate names. A `DomainEvent` subclass must define its own non-empty `event_type`.

Event tables (`outbox`, `outbox_delivery`, `inbox`) are defined once in `event_tables(metadata)`. A module adds them in its own Alembic revision with `create_event_tables(schema)` and removes them with `drop_event_tables(schema)`; the module template is unchanged, so no existing migration chain gains a revision. Both helpers take an optional `bind` connection, defaulting to the Alembic connection, so tests can build a throwaway schema from the same definition.

The dispatcher needs a wake-up after events commit. The publisher takes an optional `on_commit` callback (default no-op). It registers session listeners that call it once after a commit that wrote events; a rollback drops it. The listeners act only on the outermost transaction: a savepoint release or rollback (`session.in_nested_transaction()`) neither fires nor drops the wake-up, because the row is not committed until the outer transaction commits. No process-wide signal is used.

## Consequences

- An event is stored if and only if its change commits; delivery is at least once and handled by the dispatcher (ticket 02).
- A module adopting events needs one migration calling `create_event_tables`; publishing without the tables fails.
- Payloads hold IDs and enums only and are never logged.
- Use cases that mix publishing with repositories using savepoints still wake the dispatcher only after the real commit.
- Every `DomainEvent` subclass defines its own `event_type`, so an intermediate abstract event base needs a deliberate change to that rule.
- Dispatcher, retry and dead-letter design will be added to this ADR or a follow-up by ticket 02.

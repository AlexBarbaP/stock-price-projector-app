# 01: Domain event port and transactional outbox

**Spec:** docs/specs/02-domain-events-notifications.md (Grill Decisions override the body)
**Plan:** docs/plans/02-domain-events-notifications/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** A module's use case can publish a domain event through the `EventPublisher` port. The event is written to that module's `outbox` table in the same database transaction as the aggregate change: if the change commits, the outbox row exists; if it rolls back, no row exists. This ticket adds the ports, the event-table definitions and migration helper, the outbox publisher, and the `notifications` schema's event tables (the module subscribes from ticket 03 on). No delivery yet.

**Blocked by:** None - can start immediately

**Status:** open

- [ ] `app/ports/events.py`: `DomainEvent`, `EventPublisher`, `Subscription`, `HandlerContext` and `EventDeadLettered` exactly as in the shared contract; no `app.platform` or FastAPI import (application code imports this file)
- [ ] `app/platform/events/tables.py` and `migration.py`: `event_tables(metadata)`, `create_event_tables(schema)` and `drop_event_tables(schema)`; indexes for due deliveries (`status`, `next_attempt_at`) and undispatched outbox rows
- [ ] `app/platform/events/outbox.py`: `OutboxEventPublisher(session, schema)` serialising the event's Pydantic payload to JSONB, plus an event-type registry (`event_type` string → class) that refuses duplicate names
- [ ] Migration `0002` in `notifications`' own Alembic env calling `create_event_tables("notifications")`; the module template (`tools/new_module.py`) is unchanged
- [ ] An `after_commit` hook on the session, registered by the publisher, records that new events were committed (the wake-up signal ticket 02 consumes); a no-op until then
- [ ] Payloads hold IDs and enums, never secrets; event payloads are never logged
- [ ] Tests, seam 1 (real Postgres, throwaway schema built with `create_event_tables`, test-only event class): publish inside a transaction that commits → one outbox row with the right type and payload; publish then roll back → no row; two events in one transaction keep their order by `occurred_at` and ID; the wake-up signal fires only after commit
- [ ] Tests, migrations: the `notifications` revision applies and downgrades cleanly (extend `tests/test_migrations.py` patterns)
- [ ] Architecture tests stay green (`app/ports/events.py` is application-level, not shared kernel)
- [ ] Doc-writer: glossary entries **Domain event** and **Outbox**; context-map note that events need `create_event_tables` in the publisher's schema

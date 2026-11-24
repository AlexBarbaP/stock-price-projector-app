# 10 Event port typing and checks (cleanup)

Leftovers 1, 11, 13, 14, 15 from `python3 scripts/backlog_report.py leftovers 02`. `backend/src/app/ports/events.py`, ADR 0022.

## Acceptance criteria

- Abstract shared event base classes can opt out of the "subclass sets its own `event_type`" rule; concrete events still must set it (tests for both).
- `Subscription` is generic in its event type, so pyright checks that a handler's parameter matches the subscribed event.
- `DomainEvent.occurred_at` is an aware datetime (`AwareDatetime`); naive values are rejected.
- A test (or startup check) fails when `collected_event_publishers()` lists a module without event tables, or a module that has an outbox is missing from the list.
- `HandlerContext` exposing `AsyncSession`: document it as adapter-facing in ADR 0022 (doc step) or replace it with an opaque unit-of-work type; choose the smaller change.
- `make check` passes.

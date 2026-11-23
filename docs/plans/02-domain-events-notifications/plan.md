# Plan: 02 Domain events and notifications

**Spec:** [docs/specs/02-domain-events-notifications.md](../../specs/02-domain-events-notifications.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

`scripts/backlog.py` reads the approval line, the **Task graph** table, the **Milestones** table and the **Decision log** table header; their format is fixed by the 00e plan and ADR 0014.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Transactional outbox, in-process dispatcher with retry and dead letter, notifications raised from events | 1350 |
| M2 | Unhandled-error notifications, the Notifications screen and API, unread badge and Dashboard tile | 1100 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | outbox-publish | Domain event port and transactional outbox | — | complex | | ✓ | 450 | M1 |
| 02 | dispatcher | In-process dispatcher: subscriptions, inbox, retry, dead letter, wake-up and poll | 01 | complex | | | 550 | M1 |
| 03 | raise-notifications | Notification aggregate, raised from events; dead letters become notifications | 02 | standard | | ✓ | 350 | M1 |
| 04 | unhandled-errors | Unhandled errors in requests and jobs become throttled notifications | 03 | standard | | | 300 | M2 |
| 05 | notifications-screen | Notifications API and screen: list, unread filter, mark read, mark all read | 03 | standard | ✓ | | 600 | M2 |
| 06 | unread-badge-tile | Unread count in the navigation and the Dashboard tile | 05 | standard | ✓ | | 200 | M2 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

Tickets 04 and 05 can run in parallel (neither is a schema task, only 05 is UI).

## Shared contract for tickets 01–06

- **Ports (`app/ports/events.py`).** `DomainEvent`: a frozen Pydantic model base with `event_id: UUID`, `occurred_at: datetime` and a class-level `event_type: ClassVar[str]` (`"<module>.<EventName>"`, stable, stored in the outbox). `EventPublisher` protocol: `async publish(event: DomainEvent) -> None`. `Subscription`: `event_type: type[DomainEvent]`, `handler_name: str` (unique, `"<module>.<name>"`), `module: str` (the subscriber, whose schema holds the inbox), `handle: Callable[[DomainEvent, HandlerContext], Awaitable[None]]`. `HandlerContext` gives the handler the subscriber's transaction (to build its repositories) and the Clock. `EventDeadLettered(DomainEvent)`, `event_type = "events.EventDeadLettered"`, fields `publisher_module`, `dead_event_type`, `dead_event_id`, `handler_name`, `attempts`.
- **Adapters (`app/platform/events/`).** `tables.py` (`event_tables(metadata)` → `outbox`, `outbox_delivery`, `inbox`) and `migration.py` (`create_event_tables(schema)` / `drop_event_tables(schema)` for a module's Alembic revision); `outbox.py` (`OutboxEventPublisher(session, schema)`, the module-bound publisher, plus the event-type registry for deserialisation); `dispatcher.py` (`Dispatcher(session_factory, clock, settings, publishers: list[str], subscriptions: list[Subscription])` with `run_once() -> DispatchReport`, `start()`, `stop()`, `wake()`); `retry.py` (pure `next_attempt_delay(attempt, base, cap)` and `is_dead(attempts, max_attempts)`).
- **Tables (per module schema).** `outbox(event_id PK, event_type, payload JSONB, occurred_at, dispatched_at NULL)`; `outbox_delivery(event_id, handler_name, status pending|delivered|dead, attempts, next_attempt_at, last_error_kind, PK(event_id, handler_name))`; `inbox(handler_name, event_id, processed_at, PK(handler_name, event_id))`. Indexes for the dispatcher's due-work queries. `last_error_kind` is the exception class name only.
- **Composition.** Each module exposes `subscriptions() -> list[Subscription]` from `adapters/inbound/events.py` when it subscribes, and lists itself as a publisher when its schema has event tables. `app/platform/app_factory.py` collects both and starts the dispatcher in the lifespan when `Settings.events_dispatcher_enabled` (default true; tests set false and call `run_once()`).
- **Settings.** `events_max_attempts = 5`, `events_backoff_base_seconds = 1`, `events_backoff_cap_seconds = 300`, `events_poll_interval_seconds = 5`.
- **Notifications module.** Aggregate `Notification`; use cases `RaiseNotification`, `MarkRead`, `MarkAllRead`, `ReportUnhandledError`; queries `ListNotifications`, `UnreadCount`; published interface `NotificationsApi` in `app/notifications/application/api.py` with `report_unhandled_error(fingerprint, source, reference_id)`.
- **Endpoints (`api_v1`, protected by spec 01).** `GET /notifications?unread=&cursor=&limit=` → `listNotifications` (`CursorPage[NotificationView]`, `MAX_PAGE_SIZE` 100); `GET /notifications/unread-count` → `getUnreadNotificationCount` (`{"count": int}`); `POST /notifications/{notification_id}/read` → `markNotificationRead` (204, 404 problem when unknown, idempotent); `POST /notifications/read-all` → `markAllNotificationsRead` (`{"marked": int}`).
- **Test publisher.** Infrastructure tests use a throwaway schema created with `create_event_tables` and a test-only event class; no production module is made to publish fake events.

## Contracts with other specs

What spec 02 publishes; later specs use these names exactly.

| Contract | Where | Used by |
| --- | --- | --- |
| `DomainEvent`, `EventPublisher`, `Subscription`, `HandlerContext`, `EventDeadLettered` | `app/ports/events.py` | every publishing or subscribing spec (03, 04, 05, 07, 08, 10, 12) |
| `create_event_tables(schema)`: a module's first event-using migration adds its `outbox`, `outbox_delivery` and `inbox` | `app/platform/events/migration.py` | 03 `marketdata`, 04 `portfolio`, 07 `taxation`, 08 `valuation`, 10 `withdrawal` |
| `OutboxEventPublisher` bound to a module's request transaction: an event published in a use case commits or rolls back with the change | `app/platform/events/outbox.py`, wired by each module's inbound adapter | same |
| `subscriptions()` in a module's `adapters/inbound/events.py`, collected by `app_factory`; handlers get idempotency from the dispatcher's inbox and need no dedup code of their own | module adapters, `app/platform/app_factory.py` | 07, 10, 12, and `notifications` handlers added by 03 and 12 |
| Event classes are defined in the publisher's `application/api.py`; subscribers import them only from there | each publisher | all |
| `Dispatcher.run_once()` with `FixedClock` as the test entry point for event chains | `app/platform/events/dispatcher.py` | 07, 10, 12 tests |
| Notification kinds are a closed enum in the `notifications` domain; a spec adds its kind, a handler in `app/notifications/adapters/inbound/events.py` mapping its event to `RaiseNotification`, and the icon in the frontend kind map | `notifications` module, `frontend/src/features/notifications/kinds.ts` | 03 (`price_update_failed`, `provider_unavailable`), 12 (`limit_price_reached`, `valuation_label_changed`, `plan_month_started`) |
| `RaiseNotification` is idempotent per source event ID; a stronger dedup key (12) is added by that spec as an additive column | `notifications` | 12 |
| Notification link: `{screen: "symbol" \| "withdrawal_plan" \| "wallet" \| "import" \| "settings", id?: str}`; the frontend maps screens to routes, a spec adding a screen adds its entry | `NotificationView.link`, `frontend/src/features/notifications/links.ts` | 03, 12 |
| `report_unhandled_error` and the `reporting_unhandled_errors(source, run_id)` async context manager for background jobs | `app/platform/errors.py` | 03 job runner and every later job |
| Dashboard tile `unread-notifications` (order 50) and nav item `notifications` flipped to `ready` | `frontend/src/features/dashboard/tiles.ts`, `frontend/src/features/shell/nav.ts` | — |

## Spec acceptance coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| An event published inside a unit of work is stored in the same transaction and not stored on rollback | 01 |
| Events dispatched in process at least once; a duplicate delivery changes nothing | 02, 03 |
| Failing handlers retried with backoff, then dead-lettered; every dead letter creates a notification | 02, 03 |
| An unhandled error in a request or job creates a notification (throttled per fingerprint) and a structured log with the correlation ID | 04 |
| The Notifications screen lists notifications (paginated, unread filter) with mark read and mark all read | 05 |
| The unread count shows in the navigation and on a Dashboard tile | 06 |
| Nothing is sent outside the app | 03, 05 |
| Context map and glossary updated (Domain event, Outbox, Dead letter, Notification); an ADR records the outbox and dispatcher design | 01, 02, 03, 04 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | How do modules get their event tables? | Module template migration for all modules; a helper each module calls in its own migration | Helper (Grill Decision 7) | Changing the template would add a revision to all seven existing chains, colliding with identity's 0002/0003 from spec 01; most modules need the tables only when their spec arrives. |
| 2026-11-23 | plan | How does the job runner (spec 03) report unhandled errors when 02 has no jobs yet? | Wait for 03; give 02 a job wrapper | `reporting_unhandled_errors` context manager in 02, tested with a fake job | Keeps A14's "request or job" in 02's acceptance and gives 03 a ready seam. |
| 2026-11-23 | plan | Where do the notification table's throttle columns go? | In 04 with the reporter; in 03 with the table | In 03 | Keeps 04 free of schema changes, so 04 and 05 can run in parallel. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |

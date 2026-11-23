---
id: "02"
title: Domain events and notifications
depends_on: ["01", "D02", "D03"]
prd_refs: [A6, A7, A14, F32, F33, F34, F36, F4]
modules: [notifications]
---
# 02 — Domain events and notifications

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

Several features need side effects across modules:

- A failed data update must notify the owner.
- A recorded sale must recalculate the plan.
- Portfolio changes must update Taxation's projection.

The architecture forbids modules from calling each other's internals or writing across schemas (A6, A8), so the app needs a reliable domain-event mechanism. The owner also needs one place inside the app where these alerts appear, because nothing is sent outside it (F32).

## Solution

A small in-process event infrastructure built on the **transactional outbox** pattern (A7):

- An aggregate change and its events are written in the same database transaction.
- A dispatcher delivers each event to its subscribed handlers in process, at least once.
- Handlers are idempotent. Failures are retried with backoff and then dead-lettered.
- A dead-lettered event creates a notification.

The `notifications` module receives events from other modules and turns them into **in-app notifications**. The owner sees them on a Notifications screen with an unread count, can mark them read, and sees the unread count on a Dashboard tile. Any unhandled error in a request or job also creates a notification (A14).

## User Stories

1. As the owner, I want every important event in the app to produce an in-app notification, so that I don't miss it (F32).
2. As the owner, I want a Notifications screen listing notifications newest first, so that I can review what happened (F32, F33).
3. As the owner, I want each notification to show a title, short message, time and a link to the related screen where there is one, so that I can act on it.
4. As the owner, I want an unread count in the navigation, so that I see at a glance that something needs attention (F32).
5. As the owner, I want an unread-notifications tile on the Dashboard, so that the overview tells me what's new (F33).
6. As the owner, I want to mark a single notification read, so that I can clear what I've handled (F32).
7. As the owner, I want to mark all notifications read at once, so that I can clear the list quickly.
8. As the owner, I want the list paginated, so that a long history stays fast (A12, F36).
9. As the owner, I want to filter the list to unread only, so that I can focus on new items.
10. As the owner, I want nothing sent outside the app (no e-mail, push or messaging), so that my data stays local (F32, Functionality non-goals).
11. As the owner, I want a notification when an event can't be processed after its retries, so that a silent failure can't hide a missing recalculation (A7).
12. As the owner, I want a notification when a request or job hits an unhandled error, so that I know something broke even if I wasn't looking (A14).
13. As the owner, I want repeated identical errors not to flood the list, so that one fault doesn't bury other notifications.
14. As the owner, I want an event processed exactly once in effect, even if it's delivered twice, so that I never get duplicate notifications or double recalculations (A7).
15. As the owner, I want events to survive an app restart, so that a crash between a change and its follow-on work doesn't lose the follow-on work (A7).
16. As the owner, I want an event never published for a change that was rolled back, so that the app doesn't react to things that didn't happen (A7).
17. As the owner, I want notification text free of financial amounts and secrets in the logs, so that logs stay safe to read (A14).
18. As the owner, I want the Notifications screen to load in under a second, so that it feels instant (F36).
19. As the owner, I want a module to raise a notification just by publishing an event, so that later features add alerts without changing the notifications module's core.

## Implementation Decisions

- **Event infrastructure:**
  - It's cross-cutting technical machinery, not a bounded context. It lives as shared application infrastructure that modules use through ports: an `EventPublisher` port the application layer calls, plus outbox adapters.
  - Event types are published in each module's application API (A6). The shared kernel (A9) isn't widened. If a base event type must be shared, an ADR is needed.
- **Outbox (A7):**
  - Each module has an outbox table in its own schema (A8: no cross-schema writes). The unit of work writes aggregate changes and outbox rows in one transaction.
  - A dispatcher polls the outboxes, or is woken after commit. It delivers events in process to registered handlers, records each delivery per handler, retries with exponential backoff, and dead-letters after the maximum number of attempts.
- **Handler idempotency:** each handler records processed event IDs in its own module's inbox table, in the same transaction as its effect. A redelivered event is a no-op.
- **Dead letter:** when an event is dead-lettered, an `EventDeadLettered` event is published. The `notifications` handler turns it into a notification.
- **Unhandled errors:** the HTTP exception handler and the job runner catch unhandled exceptions, log them with the correlation ID (A14), and publish `UnhandledErrorOccurred`, which becomes a notification. Notifications for the same error fingerprint are throttled.
- **Notifications module:**
  - `Notification` aggregate: ID, kind, title, message, link target, created-at, read-at, plus a source event ID used for idempotency.
  - Invariant: read-at, once set, isn't cleared.
  - Use cases: `RaiseNotification` (driven by event handlers), `MarkRead`, `MarkAllRead`.
  - Query: `ListNotifications` (cursor-paginated, unread filter) and `UnreadCount`, read from a read adapter straight into DTOs (A4).
  - Each later spec adds a handler mapping its event to a notification kind: 03 data-update failure, 12 limit price, label change, new plan month.
- **Schema:**
  - The `notifications` schema has `notification` (index on created-at, and on read-at for the unread count) and its inbox.
  - The outbox and inbox tables follow one template, which each module adds to its own schema by migration.
- **REST endpoints (`/api/v1`):**
  - `GET /notifications?unread=&cursor=&limit=` (maximum page size enforced)
  - `GET /notifications/unread-count`
  - `POST /notifications/{id}/read`
  - `POST /notifications/read-all`
  - All require a session.
- **Frontend:**
  - The Notifications screen.
  - An unread badge in the navigation, polled or refetched on focus through TanStack Query.
  - The Dashboard unread tile, added to the shell from 01.
- **Settings owned:** none in this spec. Retry counts and backoff are configuration, not owner settings.
- **Observability:** dispatcher metrics in the logs: delivered, retried, dead-lettered (A14).

## Testing Decisions

- **Seams (proposed — confirm in grill):**
  1. The event infrastructure's public interface (publish inside a unit of work, then let the dispatcher run) against a real database.
  2. The notifications HTTP API.
- **Unit:** retry and backoff schedule, and the dead-letter decision, with a fixed Clock. Notification read rules.
- **Property-based:** for any sequence of duplicate deliveries of the same events, the effect equals a single delivery.
- **Integration (real Postgres):**
  - A rolled-back transaction leaves no outbox row.
  - A committed change dispatches.
  - A crash between commit and dispatch delivers after restart.
  - A handler that always fails is dead-lettered after N attempts and a notification appears.
  - A redelivered event creates no duplicate.
- **API:** list pagination and the maximum page size, unread filter, mark read, mark all read, unread count, and 401 without a session (covered by 01's every-endpoint test).
- **N+1:** listing a page of notifications runs a constant number of queries.

## Acceptance Criteria

- [ ] An event published inside a unit of work is stored in the same transaction as the change and isn't stored when the change rolls back.
- [ ] Events are dispatched in process at least once, and handlers are idempotent (a duplicate delivery changes nothing).
- [ ] Failing handlers are retried with backoff and then dead-lettered. Every dead letter creates a notification.
- [ ] An unhandled error in a request or job creates a notification (throttled per error fingerprint) and a structured log with the correlation ID.
- [ ] The Notifications screen lists notifications (paginated, unread filter) and supports mark read and mark all read.
- [ ] The unread count shows in the navigation and on a Dashboard tile.
- [ ] Nothing is sent outside the app.
- [ ] The context map and glossary are updated (Domain event, Outbox, Dead letter, Notification). An ADR records the outbox and dispatcher design.

## Out of Scope

- Data-update failure notifications → 03.
- Limit-price, label-change and new-plan-month notifications → 12.
- E-mail, push or messaging (Functionality non-goals).
- Event sourcing or an external message broker (Architecture non-goals).

## Open Questions for the Grill

1. **Polling dispatcher or after-commit wake-up?** *Recommendation:* after-commit wake-up plus a slow poll (every few seconds) as a safety net for restarts.
2. **Retry policy?** *Recommendation:* 5 attempts with exponential backoff from 1 s, capped at 5 minutes, then dead-letter.
3. **Do notifications expire or get deleted?** *Recommendation:* keep them all for now. Pagination keeps the list fast.
4. **Throttling window for repeated unhandled errors?** *Recommendation:* one notification per error fingerprint per hour, with a count.
5. **One outbox per module or a single shared one?** A8 forbids cross-schema writes. *Recommendation:* one outbox per module schema, read by one dispatcher.

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above.

1. **Wake-up and poll.** The dispatcher is woken after each commit that wrote outbox rows, and also polls every 5 seconds as a safety net for restarts. It runs as one asyncio task in the API process lifespan; tests drive it through `Dispatcher.run_once()` instead.
2. **Retry policy.** 5 attempts. Backoff starts at 1 s and doubles, capped at 5 minutes. After the fifth failure the delivery is dead-lettered. Attempts, base, cap and poll interval are `Settings` values (configuration, not owner settings).
3. **Retention.** Notifications are kept forever; cursor pagination keeps the list fast.
4. **Error throttling.** One "Unexpected error" notification per error fingerprint per hour. Repeats inside the hour increase its occurrence count instead of adding a notification.
5. **One outbox per module.** Each module that publishes or subscribes gets `outbox`, `outbox_delivery` and `inbox` tables in its own schema. One dispatcher reads every registered module's outbox.
6. **Test seams.** Confirmed: (1) the event infrastructure's public interface against a real Postgres container (publish inside a unit of work, commit or roll back, then `Dispatcher.run_once()` with `FixedClock`), including the Hypothesis property for duplicate deliveries; (2) the notifications HTTP API. Added: (3) the notification screens through Vitest + Testing Library with the generated client mocked. The retry schedule is unit-tested as a pure function.
7. **Event tables from one helper, not the module template.** `app.platform.events` provides the table definitions and a migration helper; a module adds them with its own migration the first time it publishes or subscribes (spec 02 adds them to `notifications`). `tools/new_module.py` stays unchanged, so existing modules' revision chains are not disturbed (proposed — owner to confirm at plan review).
8. **Event types and ports.** `app/ports/events.py` holds the application-level `DomainEvent` base (event ID, occurred-at, a stable `event_type` name), the `EventPublisher` port and the `Subscription` type. It is a cross-cutting application port, not the shared kernel (the kernel stays as ADR 0003 lists). Concrete event classes live in each publisher's `application/api.py`. An ADR records this (proposed — owner to confirm at plan review).
9. **Idempotency through the inbox, owned by the dispatcher.** The dispatcher inserts the `(handler, event ID)` inbox row and runs the handler in one transaction in the subscriber's schema. A duplicate delivery finds the row and does nothing, so handlers need no idempotency code of their own (proposed — owner to confirm at plan review).
10. **Dead letter.** Delivery state is kept per handler in the publisher's `outbox_delivery`. Dead-lettering a delivery writes `EventDeadLettered` (publisher module, event type, handler, event ID, attempts) to the same outbox in the same transaction. A dead-lettered `EventDeadLettered` is only logged, never re-published, so it cannot loop (proposed — owner to confirm at plan review).
11. **Unhandled errors go through the published interface, not the outbox.** The platform's error reporter is not a module and has no schema, and the failing request's transaction is already rolled back. So the HTTP exception handler and the job wrapper call `NotificationsApi.report_unhandled_error(...)` in a fresh transaction. No `UnhandledErrorOccurred` outbox event exists. If reporting itself fails, it is only logged (proposed — owner to confirm at plan review).
12. **Fingerprint.** Exception class plus the innermost frame inside `app` (module and function), never the message, which may hold values. The reference ID shown in the notification is the request's correlation ID, or the job's run ID (proposed — owner to confirm at plan review).
13. **Notification shape.** Kind, severity (`info`, `warning`, `error`), title, message, link (screen name plus an optional ID), created-at, read-at, source event ID (unique when set), fingerprint and occurrence count. Kinds in this spec: `event_dead_lettered` and `unexpected_error`; later specs add theirs. Titles and messages are never logged (proposed — owner to confirm at plan review).
14. **Mark all read.** One set-based command updates every unread notification of the owner. This is a deliberate exception to "one command changes one aggregate" because the aggregates are independent and the invariant (read-at never cleared) holds per row (proposed — owner to confirm at plan review).
15. **Unread badge refresh.** TanStack Query refetches the unread count on window focus and every 60 seconds, and after any mark-read (proposed — owner to confirm at plan review).
16. **Dashboard tile.** Unread count plus the three latest notifications (D02).
17. **Nothing leaves the app.** The `notifications` module has no outbound adapter except its database. No e-mail, push or messaging client is added.

## Further Notes

This spec is placed right after 01 so every later spec can publish events from its first task. It's the reliability backbone for F28 recalculations and F31 alerts.

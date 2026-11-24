# Plan: 02 Domain events and notifications

**Spec:** [docs/specs/02-domain-events-notifications.md](../../specs/02-domain-events-notifications.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

`scripts/backlog.py` reads the approval line, the **Task graph** table, the **Milestones** table and the **Decision log** table header; their format is fixed by the 00e plan and ADR 0014.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Transactional outbox, in-process dispatcher with retry and dead letter, notifications raised from events | 1350 |
| M2 | Unhandled-error notifications, the Notifications screen and API, unread badge and Dashboard tile | 1100 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | outbox-publish | Domain event port and transactional outbox | — | complex | | ✓ | 450 | M1 |
| 02 | dispatcher | In-process dispatcher: subscriptions, inbox, retry, dead letter, wake-up and poll | 01 | complex | | | 550 | M1 |
| 03 | raise-notifications | Notification aggregate, raised from events; dead letters become notifications | 02 | standard | | ✓ | 350 | M1 |
| 04 | unhandled-errors | Unhandled errors in requests and jobs become throttled notifications | 03 | standard | | | 300 | M2 |
| 05 | notifications-screen | Notifications API and screen: list, unread filter, mark read, mark all read | 03 | standard | ✓ | | 600 | M2 |
| 06 | unread-badge-tile | Unread count in the navigation and the Dashboard tile | 05 | standard | ✓ | | 200 | M2 |
| 07 | hide-sql-params | Hide SQL parameters in logs; fix context map edges | — | standard |  |  | 40 | M1 |
| 08 | dispatcher-hardening | Dispatcher hardening | — | standard |  |  | 60 | cleanup |
| 09 | dispatcher-batch-handlers | Batch handler calls in the dispatcher | 08 | complex |  |  | 60 | cleanup |
| 10 | event-port-typing | Event port typing and checks | — | standard |  |  | 60 | cleanup |
| 11 | notifications-backend-hardening | Notifications backend hardening | — | standard |  |  | 130 | cleanup |
| 12 | notifications-frontend-polish | Notifications frontend polish | 11 | standard | ✓ |  | 60 | cleanup |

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
| 2026-11-23 | 01 | How does the outbox publisher hand the after-commit wake-up signal to the dispatcher? | Process-wide global signal; flag in Session.info read by someone else; optional on_commit callback on OutboxEventPublisher | Optional keyword on_commit: Callable[[], None] (default no-op) on OutboxEventPublisher(session, schema); listeners on the session fire it once after a commit that wrote events, a rollback drops it | Keeps the contract signature OutboxEventPublisher(session, schema), avoids global state across tests, and lets ticket 02 pass Dispatcher.wake from app.state when wiring a module's publisher |
| 2026-11-23 | 01 | How do create_event_tables/drop_event_tables work outside an Alembic revision (the seam-1 throwaway schema)? | Separate test helper; optional bind argument | Optional bind: Connection argument, defaulting to op.get_bind(); tables are built from the one event_tables(MetaData(schema)) definition and created with create_all/drop_all | One table definition serves migrations, the publisher (tables_for(schema), cached) and tests; no hand-copied op.create_table DDL to drift |
| 2026-11-23 | 02 | How does one run_once deliver many (event, handler) pairs with handler isolation and still stay within query_budget()? | One subscriber transaction per delivery; one transaction per subscriber module with a savepoint per handler call | One transaction per subscriber module: one INSERT ... ON CONFLICT DO NOTHING RETURNING for all its inbox rows, each newly inboxed handler call in its own savepoint, failed calls' inbox rows removed with one DELETE before commit; outcomes recorded per publisher with one executemany UPDATE | A transaction per delivery repeats the inbox insert per delivery (N+1); savepoints keep one failing handler from affecting the others while inbox row and effect still commit together |
| 2026-11-23 | 02 | Where does the dispatcher get IDs for EventDeadLettered events? | Add an IdGenerator to the contract signature; optional ids keyword defaulting to Uuid7Generator; deterministic uuid5 | Optional keyword ids: IdGenerator (default Uuid7Generator); app_factory passes app.state.ids | Keeps the contract signature Dispatcher(session_factory, clock, settings, publishers, subscriptions) and still takes IDs from the ID generator port |
| 2026-11-23 | 02 | How does app_factory collect publishers and subscriptions, and how do tests inject their own? | Import-time discovery of adapters/inbound/events.py; explicit lists in app_factory | Explicit collected_event_publishers() and collected_event_subscriptions() in app_factory (empty until ticket 03 adds notifications); create_app takes keyword event_publishers/event_subscriptions overrides; the dispatcher is app.state.dispatcher and modules pass on_commit=app.state.dispatcher.wake | Explicit composition is greppable and import-linter friendly; the overrides let the lifespan be tested with a throwaway schema |
| 2026-11-23 | 02 | When is the events.dispatch metrics line logged, and how are delivery collections bounded? | Every pass; only passes with work | Only passes that delivered, retried or dead-lettered something; BATCH_SIZE 100 outbox rows and due deliveries per publisher per pass, the background task repeats passes while work was done | A line every 5 s poll would be noise; A14 asks for work done |
| 2026-11-23 | 03 | Where does the notifications handler get notification IDs, since HandlerContext has only session and clock? | Add ids to HandlerContext; module-level Uuid7Generator in the inbound adapter | Module-level Uuid7Generator in adapters/inbound/events.py | Keeps the shared HandlerContext contract unchanged; inbound adapters may use app.platform. |
| 2026-11-23 | 03 | How is the notification link stored and what does the repository port expose? | JSON column; two columns | link_screen and link_id text columns; port has add and exists_for_source_event only | Simple, checkable (link_id needs link_screen); get/save/list arrive with tickets 04 and 05. |
| 2026-11-23 | 07 | How do we keep driver error text (asyncpg DETAIL failing row, 'invalid input for query argument') and Pydantic input_value out of logged exceptions? | (a) per-call-site handling in the dispatcher; (b) one structlog processor in app.platform.logging, app-wide | (b) redact_exception_values processor, run before format_exc_info in the shared chain (structlog and stdlib foreign records): if the exception chain (__cause__/__context__) holds a SQLAlchemy StatementError/DBAPIError, an asyncpg exception or a Pydantic ValidationError, exc_info is dropped and only error (class), db_error (driver class), sqlstate or error_locations are logged. The dispatcher's ValidationError branch was removed in favour of it and handler_failed now logs stage=load\|handle (N2). | Exceptions are logged from several places (dispatcher x3, outbox wake-up, problems.py unhandled_exception, stdlib loggers); one processor covers all of them and future call sites, and chained exceptions are handled in one place. Cost: tracebacks of such errors are lost; class, SQLSTATE and stage remain for diagnosis. |
| 2026-11-24 | 07 | How to get make gate past the sandbox Docker TLS failure? | owner runs gate\|disable sandbox | owner disabled the sandbox in settings.local.json | Docker build could not verify registry TLS inside the sandbox; guards still apply |
| 2026-11-24 | 04 | Template test requires application/api.py unchanged, but the ticket fills NotificationsApi in | exempt api.py in the generator comparison test\|put the Protocol elsewhere | exempt api.py in the comparison test | The template says to replace the placeholder; the spec fixes NotificationsApi in api.py |
| 2026-11-24 | 04 | How does app.platform reach NotificationsApi without importing adapters | module-level configure_error_reporting set by create_app\|app.state lookup | module-level configure_error_reporting set by create_app | Jobs have no request or app; the signature reporting_unhandled_errors(source, run_id) is fixed |
| 2026-11-24 | 05 | How does MarkAllRead stay one command on one aggregate? | load all unread aggregates and save each\|one set-based UPDATE through the repository port | one set-based UPDATE through the repository port (mark_all_read returns the count) | Grill Decision 14: constant queries, no N+1; mark_read domain rule is trivially the same (read_at = now where unread) |
| 2026-11-24 | 04 | Exempt application/api.py from the module-template equality test? | exempt content, keep presence check\|move interface elsewhere | exempt content, keep presence check | Template says replace the placeholder; reviewer judged it legitimate |
| 2026-11-24 | 05 | Implementer role check flags docs after the repair rebase | treat as violation\|accept | accept | range-diff shows the docs come from the doc-writer's commit replayed by the rebase; the implementer only merged repository save methods |
| 2026-11-24 | 06 | Which notifications does the Dashboard tile list? | latest three overall\|latest three unread | latest three unread | Tile is titled Unread notifications and shows the unread count; listing read items would contradict it. Uses listNotifications unread=true limit=3. |
| 2026-11-24 | 10 | HandlerContext exposes AsyncSession: document in ADR 0022 or replace with an opaque unit-of-work type? | document as adapter-facing in ADR 0022; opaque unit-of-work type | document as adapter-facing in ADR 0022 | Smaller change; a docstring note was added in ports/events.py, the ADR text is left to the doc-writer |
| 2026-11-24 | 11 | How to make NotificationRepository.save concurrency safe | guarded atomic SQL only; row locks only; locks plus guarded SQL | advisory xact lock per fingerprint in newest_for_fingerprint, FOR UPDATE in get, and guarded save (COALESCE read_at, GREATEST occurrences) | Serializes concurrent reports (no duplicate first notification, no lost increment) while the guarded UPDATE keeps read_at set-once even for a stale aggregate |
| 2026-11-24 | 11 | Which LinkScreen values stay | keep all; trim to spec/glossary-named | symbol, withdrawal_plan, settings (dropped wallet, import) | Only those are defined by a spec or glossary term; frontend links.ts and tests adjusted minimally |
| 2026-11-24 | 11 | Trim LinkScreen to symbol, withdrawal_plan, settings? | trim\|keep wallet and import | keep wallet and import | Specs 04 and 05 define the Wallet and Import screens; the ticket's trim was based on a wrong reading |
| 2026-11-24 | 08 | Implementer role check flags ADR 0022 after the repair rebase | treat as violation\|accept | accept | The ADR change is the doc-writer's replayed commit; the repair commit 0766373 touches only test_dispatcher.py |
| 2026-11-24 | 09 | How does a batch handler keep per-event outcomes when one event fails? | A: optional handle_many on Subscription (built by typed subscribe_many); one savepoint for the batch call, on failure roll it back and handle each event alone in its own savepoint via handle (which calls handle_many with one event) \| B: batch handler returns per-event results | A | Simplest correct design: handlers stay all-or-nothing and need no result protocol; outcomes, inbox cleanup and retry/dead-letter stay per event exactly as today. Cost: a failed batch runs its events again one by one (the failure path is not N+1 free, the success path is). A one-event batch skips the batch call so it is never run twice. |
| 2026-11-24 | 09 | Fix review 09-r1 NB1 (empty or one-event batch after load failures) before landing? | fix now\|leftover | fix now | Correctness gap in the batch contract spec 07 will rely on; small change |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| Pydantic error locations can include payload dict keys; revisit when events gain map fields | backend/src/app/platform/events/dispatcher.py | Review 02-07-r1 N3 | 5 |  |  |
| Repeat of an already-read unexpected_error only raises its count; consider marking it unread again so the badge shows repeats (needs owner decision) | backend/src/app/notifications/application/commands/report_unhandled_error.py | Milestone review M2 O4 | 10 |  |  |
| Wrap the events dispatcher background loop with reporting_unhandled_errors once jobs exist (spec 03) | backend/src/app/platform/events/dispatcher.py | Milestone review M2 O5 | 10 |  |  |
| Enable pyright reportUnnecessaryTypeIgnoreComment globally after removing 16 stale ignores in tests | backend/pyproject.toml, backend/tests/ | Found in 02-10 fix round | 20 |  |  |
| Dispatcher: stale-outcome tests run sequentially, not as a real race; DispatchReport.expanded excluded from equality | backend/tests/events/test_dispatcher.py, platform/events/dispatcher.py | Review 08-r1 NB-2 NB-3 | 20 |  |  |
| AST architecture rule: no bare Subscription(...) outside subscribe(); clearer startup error when subscribing to an abstract event base | backend/tests/architecture/rules.py, backend/src/app/ports/events.py | Review 10-r2 #1 #3 | 25 |  |  |
| CLAUDE.md N+1 paragraph: mention that savepoint control statements are not counted (owner-edited file) | CLAUDE.md | Review 08-r2 | 2 |  |  |
| Pin lock-then-clock order in report_unhandled_error with a unit test; move the occurrence-time clamp into the aggregate so every record_occurrence caller is safe | backend/src/app/notifications/ | Review 11-r2 P6 S4 | 15 |  |  |
| Batch handlers: a recurring poison event makes its batch partners run twice per pass for up to five passes; consider batching only first attempts | backend/src/app/platform/events/dispatcher.py | Review 09-r1 NB5 | 15 |  |  |
| Share the 60 s notifications refetch options; move TileErrorBoundary to its own file; log tile failures in componentDidCatch | frontend/src/features/notifications/unread.ts, features/dashboard/ | Review 12-r1 N1 N2 N5 | 15 |  |  |
| Batch dispatcher test: make the 2-event-one-unloadable test use a raising batch handler (expect calls == [[1]], retried=2) so the double-run regression is caught; drop the redundant len(dues)==1 early return | backend/tests/events/test_dispatcher.py, platform/events/dispatcher.py | Review 09-r2 NB-A NB-C | 15 |  |  |
| RetryOnMount: write useState(() => { reset(); }) for clarity; render the Dashboard tests under StrictMode | frontend/src/features/dashboard/ | Review 12-r2 non-blocking | 10 |  |  |
| ADR 0022 stale wording: 'design above is unchanged' (l.49), event_type rule without abstract opt-out (l.12), DispatchReport missing expanded (l.31), 'batch' wording (l.39), subscribe_many not mentioned (l.51) | docs/adr/0022-transactional-outbox-for-domain-events.md | Milestone review cleanup O1 | 10 |  |  |
| In-memory notification fake save should mirror COALESCE(read_at)/GREATEST(occurrences) | backend/tests/notifications/fakes.py | Milestone review cleanup O2 | 10 |  |  |
| Switch the dead-letter notification handler to subscribe_many as the example spec 07 copies | backend/src/app/notifications/adapters/inbound/events.py | Milestone review cleanup O3 | 20 |  |  |
| Namespace the notifications advisory lock key (two-key form) so other modules' locks cannot collide | backend/src/app/notifications/adapters/outbound/notifications.py | Milestone review cleanup O4 | 5 |  |  |
| Notification reader: unknown stored enum values make the list 500; add DB CHECK constraints or map unknown screens to no link | backend/src/app/notifications/adapters/outbound/ | Milestone review cleanup O5 | 20 | ✓ |  |
| Dead letters take occurred_at from pass start while retries use failure time | backend/src/app/platform/events/dispatcher.py | Milestone review cleanup O7 | 5 |  |  |

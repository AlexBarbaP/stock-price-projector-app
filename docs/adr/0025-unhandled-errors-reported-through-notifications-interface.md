# 0025. Unhandled errors are reported through the notifications interface

- **Status:** accepted
- **Date:** 2026-11-24

## Context

The owner runs the app alone and does not watch logs. An unhandled exception in an API request or a background job must surface in the app, but without leaking values (exception messages can hold amounts, see [ADR 0023](0023-redact-exception-values-in-logs.md)) and without flooding the notification list when one fault repeats on every request. Spec 02, Grill Decisions 11 and 12; ticket 04.

The domain-event path ([ADR 0022](0022-transactional-outbox-for-domain-events.md)) does not fit. An outbox event is written in the same transaction as an aggregate change, and a failing request's transaction is already rolled back. The platform is also not a bounded context that owns an outbox.

## Decision

The platform reports unhandled errors by calling the `notifications` module's published interface, `NotificationsApi.report_unhandled_error`, in a fresh transaction. No outbox event is involved. `app.platform.errors` imports only `app.notifications.application.api`, so import-linter stays green. It holds the reporter in a module-level variable set by `create_app` (`configure_error_reporting`); this is safe because production runs one app per process, and the last app built wins in tests.

- **Fingerprint** = exception class plus the module and function of the innermost stack frame inside `app` (the innermost frame overall if none is). The exception message is never part of it, so two messages from the same fault share a fingerprint and no value leaks.
- **Throttle:** a report whose fingerprint matches the newest notification created less than one hour ago calls `record_occurrence` on it (occurrence count + 1). Otherwise a new `unexpected_error` notification (severity `error`, title "Unexpected error") is raised. The message holds the source (request method and route template, or job name) and the full reference, never the exception message.
- **Reference:** the API 500 problem body stays generic and gains a `reference_id` extension, the request's correlation ID (generated if the middleware did not set one). The notification shows that full ID, so the owner can match a screen error to a log line. Jobs use their run ID through the async context manager `reporting_unhandled_errors(source, run_id)`, which reports and re-raises.
- **The reporter never raises.** A failure to report (for example the database is down) is logged without the exception value and the original 500 or job failure carries on.
- **Accepted race:** two concurrent first reports of a new fingerprint can both find no recent notification and create two. A unique constraint or lock would add cost for a single-user app; the worst case is one duplicate notification.
- **Template exemption:** the module template's `application/api.py` holds a placeholder that a module replaces with its real published interface. `tests/test_module_generator.py` therefore checks that a module's `application/api.py` exists but does not compare it with the template output. Every other generated file is still compared. CLAUDE.md is not changed; this ADR records the exemption.

## Consequences

- A fault that fires on every request produces one notification per hour with a growing occurrence count, not one per request.
- Fingerprints group by where the fault is raised, not why; different causes in the same function merge. Accepted.
- Any future background job wraps its body in `reporting_unhandled_errors`.
- The platform now depends on one `notifications` application interface; no other module is reachable from it.
- Related: [ADR 0022](0022-transactional-outbox-for-domain-events.md) (why not an event), [ADR 0023](0023-redact-exception-values-in-logs.md) (no values in logs or reports).

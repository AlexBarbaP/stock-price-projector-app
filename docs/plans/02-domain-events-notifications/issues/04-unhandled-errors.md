# 04: Unhandled errors in requests and jobs become throttled notifications

**Spec:** docs/specs/02-domain-events-notifications.md (Grill Decisions override the body)
**Plan:** docs/plans/02-domain-events-notifications/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** When a request or a background job hits an unhandled exception, the app logs it with the correlation ID (or job run ID) as today, and raises an "Unexpected error" notification with a short reference ID. The reporter calls `NotificationsApi.report_unhandled_error` in a fresh transaction, because the failing request's transaction is already rolled back (Grill Decision 11). Repeats with the same fingerprint inside an hour increase the existing notification's occurrence count instead of adding a new one. If reporting itself fails, it is only logged, and the request still gets its 500 problem.

**Blocked by:** 03

**Status:** open

- [ ] `app/platform/errors.py`: `fingerprint(exc)` (exception class plus the innermost frame inside `app`, module and function, never the message; Grill Decision 12), `report_unhandled_error(exc, source, reference_id)` and the async context manager `reporting_unhandled_errors(source, run_id)` for jobs (re-raises after reporting)
- [ ] The problem handler's `unhandled` branch in `app/platform/problems.py` calls the reporter; the 500 body stays generic and now carries `reference_id` (the correlation ID) as an extension
- [ ] `ReportUnhandledError` use case and `NotificationsApi.report_unhandled_error`: within one hour of the newest notification for the fingerprint, call `record_occurrence`; otherwise raise a new `unexpected_error` notification; message has the reference ID and the source (request path template or job name), no exception message
- [ ] The platform imports only `app.notifications.application.api` (import-linter stays green)
- [ ] Tests, seam 1 (HTTP): a test-only route that raises → 500 problem with `reference_id`; one notification; the log line has the correlation ID and `exc_info`; ten more failures within the hour → still one notification with occurrences 11; after the clock passes an hour → a second notification; reporter failure (database down for the reporter) → still a 500 and an error log, no crash
- [ ] Tests, job: a fake job wrapped in `reporting_unhandled_errors("job:test", run_id)` that raises → one notification naming the job, the exception re-raised
- [ ] Tests: the fingerprint ignores the message (two messages, same fingerprint) and differs by raising function
- [ ] Doc-writer: ADR "Unhandled errors are reported through the notifications interface" (why no outbox event, throttling, fingerprint); context map: platform error reporter → `notifications` published interface

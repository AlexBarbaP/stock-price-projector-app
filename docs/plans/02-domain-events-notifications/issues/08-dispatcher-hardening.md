# 08 Dispatcher hardening (cleanup)

Leftovers 2, 3, 4, 5, 7, 17 from `python3 scripts/backlog_report.py leftovers 02`. ADRs 0022, 0023. Reviews in `.backlog/02/reviews/`.

## Acceptance criteria

- The dispatcher's per-handler savepoints do not trip the N+1 detector when more than 3 subscriber modules exist (stable savepoint naming or a documented exemption in test support, never a raised threshold); test with 4+ subscriber modules.
- The outcome UPDATE is guarded (`status = 'pending' AND attempts = :old`, or row locks) so two concurrent dispatchers cannot both record an outcome; test it.
- Outbox expansion counts as work, so an unsubscribed backlog drains without waiting for the next poll.
- Retry backoff is measured from the failure time, not the pass start.
- `HandlerContext`'s docstring states handlers never commit or roll back.
- The logging module docstring states the rule: never put exception text in a message or field; tracebacks are kept except for the redacted error types (ADR 0023).
- `make check` passes.

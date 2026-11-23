# 0023. Redact exception values in logs

- **Status:** accepted
- **Date:** 2026-11-24

## Context

Logs must never hold financial values or secrets (CLAUDE.md, Logging). Exception text breaks that rule without anyone writing it: asyncpg errors carry a `DETAIL` line with the failing row and "invalid input for query argument" messages, SQLAlchemy statement errors append the bound parameters, and Pydantic `ValidationError` prints `input_value`. Exceptions are logged from many places (the dispatcher, the outbox wake-up, `unhandled_exception` in `problems.py`, stdlib loggers), so handling each call site would miss future ones. Found in milestone review M1 (L1, L4); ticket 07.

## Decision

Two app-wide measures, both in `app.platform`:

- The async engine is created with `hide_parameters=True`, so SQLAlchemy errors never include bound parameter values.
- The structlog processor `redact_exception_values` (`app/platform/logging.py`) runs before `format_exc_info` in the shared chain, for structlog and stdlib foreign records. If the exception chain (`__cause__` and `__context__`) holds a SQLAlchemy `StatementError` or `DBAPIError`, an asyncpg exception or a Pydantic `ValidationError`, it drops `exc_info`. It logs instead only `error` (the exception class), `db_error` (the driver class), `sqlstate`, or `error_locations` (field paths of a validation error, never values). The dispatcher's `handler_failed` also logs `stage=load|handle`.

Rule: never put exception text (`str(exc)`, `repr(exc)`) in a log message or field. Log the class and, where useful, a stage or identifier.

## Consequences

- One place covers every current and future call site, including chained exceptions.
- Tracebacks of these errors are lost. Class, SQLSTATE, stage and field locations remain for diagnosis; to see more, reproduce locally.
- Other exception types still log tracebacks, so code must not embed sensitive values in their messages.
- Tests plant a parameter value and assert it does not appear in the logged output.

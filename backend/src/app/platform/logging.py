"""Structured JSON logging with correlation IDs and secret redaction.

Convention: never log secrets (passwords, hashes, session IDs, tokens) or
financial values (amounts, prices, quantities, holdings). The processor below
masks secret-like keys; financial values are kept out by convention and review,
because they cannot be recognised by key name reliably.

Exception text is a leak path of its own: a database driver error echoes bound
values and failing rows (asyncpg `DETAIL: Failing row contains (...)`, `invalid
input for query argument $1: '...'`), and a Pydantic `ValidationError` carries
`input_value`. `redact_exception_values` drops the traceback of any exception
whose chain holds one of those and logs only class names, the SQLSTATE and the
field locations.

The rule (ADR 0023): never put exception text in a log message or field; log the class name
(`type(e).__name__`) instead. Tracebacks are kept for ordinary exceptions and dropped only for the
redacted error types above.
"""

import logging
import sys
from collections.abc import Iterator, Mapping, Sequence
from typing import Any, cast

import structlog
from pydantic import ValidationError
from sqlalchemy.exc import StatementError

REDACTED = "[REDACTED]"
SECRET_KEY_PARTS = (
    "password",
    "token",
    "secret",
    "authorization",
    "cookie",
    "session",
    "hash",
)


def _is_secret(key: str) -> bool:
    k = key.lower()
    return any(part in k for part in SECRET_KEY_PARTS)


def _redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        mapping = cast("Mapping[Any, Any]", value)
        return {k: REDACTED if _is_secret(str(k)) else _redact(v) for k, v in mapping.items()}
    if isinstance(value, list | tuple):
        return [_redact(v) for v in cast("Sequence[Any]", value)]
    return value


def redact_processor(_logger: Any, _method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    return _redact(event_dict)


def _logged_exception(exc_info: Any) -> BaseException | None:
    if isinstance(exc_info, BaseException):
        return exc_info
    if isinstance(exc_info, tuple):
        return cast("tuple[Any, BaseException | None, Any]", exc_info)[1]
    return sys.exc_info()[1] if exc_info else None


def _chain(exc: BaseException) -> Iterator[BaseException]:
    seen: set[int] = set()
    link: BaseException | None = exc
    while link is not None and id(link) not in seen:
        seen.add(id(link))
        yield link
        link = link.__cause__ or link.__context__


def _is_driver_error(exc: BaseException) -> bool:
    return isinstance(exc, StatementError) or type(exc).__module__.startswith("asyncpg")


def _value_free_fields(exc: BaseException) -> dict[str, Any] | None:
    for link in _chain(exc):
        if isinstance(link, ValidationError):
            locations = [".".join(str(p) for p in err["loc"]) for err in link.errors()]
            return {"error_locations": locations}
        if _is_driver_error(link):
            driver = getattr(link, "orig", None) or link
            return {
                "db_error": type(driver).__name__,
                "sqlstate": getattr(driver, "sqlstate", None) or getattr(driver, "pgcode", None),
            }
    return None


def redact_exception_values(
    _logger: Any, _method: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Replace a value-bearing exception's traceback with value-free fields.

    Runs before `format_exc_info`, so the traceback (chained exceptions included) is
    never rendered for driver errors or validation errors.
    """
    exc = _logged_exception(event_dict.get("exc_info"))
    fields = _value_free_fields(exc) if exc is not None else None
    if exc is None or fields is None:
        return event_dict
    del event_dict["exc_info"]
    event_dict.setdefault("error", type(exc).__name__)
    return {**event_dict, **fields}


def configure_logging(level: str = "INFO") -> None:
    shared: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        redact_exception_values,
        structlog.processors.format_exc_info,
        redact_processor,
    ]
    structlog.configure(
        processors=[*shared, structlog.processors.JSONRenderer()],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelNamesMapping()[level]),
        logger_factory=structlog.PrintLoggerFactory(file=None),
        cache_logger_on_first_use=False,
    )
    # Route stdlib logs (uvicorn, libraries) through structlog so every line is JSON
    # carrying the bound correlation ID. Uvicorn's own access log is disabled at the
    # command line (--no-access-log); the middleware's `request` line replaces it.
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.JSONRenderer(),
            ],
            foreign_pre_chain=[structlog.stdlib.add_logger_name, *shared],
        )
    )
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error"):
        lg = logging.getLogger(name)
        lg.handlers[:] = []
        lg.propagate = True
    # The `request` line replaces uvicorn's access log (which carries query strings).
    access = logging.getLogger("uvicorn.access")
    access.handlers[:] = []
    access.propagate = False

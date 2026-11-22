"""Structured JSON logging with correlation IDs and secret redaction.

Convention: never log secrets (passwords, hashes, session IDs, tokens) or
financial values (amounts, prices, quantities, holdings). The processor below
masks secret-like keys; financial values are kept out by convention and review,
because they cannot be recognised by key name reliably.
"""

import logging
import sys
from collections.abc import Mapping, Sequence
from typing import Any, cast

import structlog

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


def configure_logging(level: str = "INFO") -> None:
    shared: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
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

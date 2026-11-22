"""Structured JSON logging with correlation IDs and secret redaction.

Convention: never log secrets (passwords, hashes, session IDs, tokens) or
financial values (amounts, prices, quantities, holdings). The processor below
masks secret-like keys; financial values are kept out by convention and review,
because they cannot be recognised by key name reliably.
"""

import logging
import sys
from collections.abc import Mapping
from typing import Any

import structlog

REDACTED = "[REDACTED]"
SECRET_KEY_PARTS = ("password", "token", "secret", "authorization", "cookie")


def _is_secret(key: str) -> bool:
    k = key.lower()
    return any(part in k for part in SECRET_KEY_PARTS)


def _redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {k: REDACTED if _is_secret(str(k)) else _redact(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_redact(v) for v in value]
    return value


def redact_processor(_logger: Any, _method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    return _redact(event_dict)


def configure_logging(level: str = "INFO") -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
            redact_processor,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
        logger_factory=structlog.PrintLoggerFactory(file=None),
        cache_logger_on_first_use=False,
    )
    # Route stdlib logs (uvicorn) through the same stdout stream.
    logging.basicConfig(stream=sys.stdout, level=level, format="%(message)s", force=True)

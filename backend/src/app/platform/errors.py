"""Reporting unhandled errors as notifications (spec 02, ticket 04).

Requests and background jobs report through `NotificationsApi.report_unhandled_error` in a fresh
transaction (the failing one is already rolled back). Reporting never raises: a failure to report
is logged and the original failure carries on. Exception messages can hold financial values, so
they reach neither the fingerprint, the notification nor the report-failure log.
"""

import hashlib
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from types import TracebackType
from uuid import UUID

import structlog

from app.notifications.application.api import NotificationsApi

log = structlog.get_logger("errors")
_api: NotificationsApi | None = None


def configure_error_reporting(api: NotificationsApi) -> None:
    """Called by the app factory; the last app built wins (one app per process in production)."""
    global _api
    _api = api


def _innermost_app_frame(tb: TracebackType | None) -> tuple[str, str]:
    """Module and function of the innermost frame inside `app`, else of the innermost frame."""
    innermost = ("", "")
    inside_app = None
    while tb is not None:
        frame = (tb.tb_frame.f_globals.get("__name__", ""), tb.tb_frame.f_code.co_name)
        innermost = frame
        if frame[0] == "app" or frame[0].startswith("app."):
            inside_app = frame
        tb = tb.tb_next
    return inside_app or innermost


def fingerprint(exc: BaseException) -> str:
    """Exception class plus where it was raised inside the app; never the message."""
    module, function = _innermost_app_frame(exc.__traceback__)
    kind = f"{type(exc).__module__}.{type(exc).__qualname__}"
    return hashlib.sha256(f"{kind}|{module}|{function}".encode()).hexdigest()[:32]


async def report_unhandled_error(exc: BaseException, source: str, reference_id: str) -> None:
    """Never raises."""
    try:
        if _api is None:
            raise RuntimeError("Error reporting is not configured.")
        await _api.report_unhandled_error(fingerprint(exc), source, reference_id)
    except Exception as failure:
        # Class name only: a driver error's text can echo bound values.
        log.error("error_report_failed", reference_id=reference_id, error=type(failure).__name__)


@asynccontextmanager
async def reporting_unhandled_errors(source: str, run_id: UUID) -> AsyncGenerator[None]:
    """Wrap a background job's run: report an unhandled exception, then re-raise it."""
    try:
        yield
    except Exception as exc:
        log.error("unhandled_job_exception", job=source, run_id=str(run_id), exc_info=exc)
        await report_unhandled_error(exc, source, str(run_id))
        raise

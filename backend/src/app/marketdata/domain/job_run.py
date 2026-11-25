"""JobRun: one run of the daily price job for one trading day (an aggregate)."""

from datetime import date, datetime
from enum import StrEnum
from uuid import UUID

from app.shared_kernel.errors import InvalidValueError


class JobRunStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


JOB_DAILY_PRICES = "daily_prices"


class JobRun:
    """A finished run: counts and provider calls, never prices."""

    def __init__(
        self,
        job_run_id: UUID,
        job: str,
        trading_day: date,
        status: JobRunStatus,
        started_at: datetime,
        finished_at: datetime,
        symbols_updated: int,
        symbols_failed: int,
        provider_calls: int,
    ) -> None:
        if started_at.utcoffset() is None or finished_at.utcoffset() is None:
            raise InvalidValueError("A job run's times must be timezone-aware.")
        if finished_at < started_at:
            raise InvalidValueError("A job run cannot finish before it started.")
        if min(symbols_updated, symbols_failed, provider_calls) < 0:
            raise InvalidValueError("A job run's counts cannot be negative.")
        self._job_run_id = job_run_id
        self._job = job
        self._trading_day = trading_day
        self._status = status
        self._started_at = started_at
        self._finished_at = finished_at
        self._symbols_updated = symbols_updated
        self._symbols_failed = symbols_failed
        self._provider_calls = provider_calls

    @property
    def job_run_id(self) -> UUID:
        return self._job_run_id

    @property
    def job(self) -> str:
        return self._job

    @property
    def trading_day(self) -> date:
        return self._trading_day

    @property
    def status(self) -> JobRunStatus:
        return self._status

    @property
    def started_at(self) -> datetime:
        return self._started_at

    @property
    def finished_at(self) -> datetime:
        return self._finished_at

    @property
    def symbols_updated(self) -> int:
        return self._symbols_updated

    @property
    def symbols_failed(self) -> int:
        return self._symbols_failed

    @property
    def provider_calls(self) -> int:
        return self._provider_calls

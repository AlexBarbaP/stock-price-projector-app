"""Outbound port: the log of daily price job runs."""

from datetime import date
from typing import Protocol

from app.marketdata.domain.job_run import JobRun


class JobRunRepository(Protocol):
    async def add(self, run: JobRun) -> bool:
        """Store the run for its (job, trading day), replacing a failed one.

        False, and nothing stored, when that day already has a succeeded run.
        """
        ...

    async def last_succeeded_day(self) -> date | None:
        """The newest trading day with a `succeeded` run, one query."""
        ...

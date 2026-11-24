"""Outbound port: the log of daily price job runs."""

from datetime import date
from typing import Protocol

from app.marketdata.domain.job_run import JobRun


class JobRunRepository(Protocol):
    async def add(self, run: JobRun) -> None: ...

    async def last_succeeded_day(self) -> date | None:
        """The newest trading day with a `succeeded` run, one query."""
        ...

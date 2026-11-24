"""SQLAlchemy `JobRunRepository` on the caller's session. Never commits."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import JobRunRow
from app.marketdata.domain.job_run import JobRun, JobRunStatus


class SqlJobRunRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, run: JobRun) -> None:
        self._session.add(
            JobRunRow(
                id=run.job_run_id,
                trading_day=run.trading_day,
                status=run.status.value,
                started_at=run.started_at,
                finished_at=run.finished_at,
                symbols_updated=run.symbols_updated,
                symbols_failed=run.symbols_failed,
                provider_calls=run.provider_calls,
            )
        )
        await self._session.flush()

    async def last_succeeded_day(self) -> date | None:
        return await self._session.scalar(
            select(func.max(JobRunRow.trading_day)).where(
                JobRunRow.status == JobRunStatus.SUCCEEDED.value
            )
        )

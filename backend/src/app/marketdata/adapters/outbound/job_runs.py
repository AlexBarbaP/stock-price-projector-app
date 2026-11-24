"""SQLAlchemy `JobRunRepository` on the caller's session. Never commits."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import JobRunRow
from app.marketdata.domain.job_run import JOB_DAILY_PRICES, JobRun, JobRunStatus


class SqlJobRunRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, run: JobRun) -> bool:
        values = {
            "id": run.job_run_id,
            "job": run.job,
            "trading_day": run.trading_day,
            "status": run.status.value,
            "started_at": run.started_at,
            "finished_at": run.finished_at,
            "symbols_updated": run.symbols_updated,
            "symbols_failed": run.symbols_failed,
            "provider_calls": run.provider_calls,
        }
        stmt = insert(JobRunRow).values(values)
        stmt = stmt.on_conflict_do_update(
            constraint="job_run_job_day_key",
            set_={k: v for k, v in values.items() if k not in ("job", "trading_day")},
            where=JobRunRow.status != JobRunStatus.SUCCEEDED.value,
        ).returning(JobRunRow.id)
        return await self._session.scalar(stmt) is not None

    async def last_succeeded_day(self) -> date | None:
        return await self._session.scalar(
            select(func.max(JobRunRow.trading_day)).where(
                JobRunRow.job == JOB_DAILY_PRICES,
                JobRunRow.status == JobRunStatus.SUCCEEDED.value,
            )
        )

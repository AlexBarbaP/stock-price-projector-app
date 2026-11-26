"""SQLAlchemy storage of the last announced Plan month."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.withdrawal.adapters.outbound.tables import PlanMonthAnnouncementRow


class SqlPlanMonthAnnouncements:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def last(self) -> str | None:
        query = select(PlanMonthAnnouncementRow.plan_month)
        return (await self._session.execute(query)).scalar_one_or_none()

    async def record(self, plan_month: str, snapshot_id: UUID, announced_at: datetime) -> None:
        values = {
            "plan_month": plan_month,
            "snapshot_id": snapshot_id,
            "announced_at": announced_at,
        }
        statement = insert(PlanMonthAnnouncementRow).values(id=True, **values)
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[PlanMonthAnnouncementRow.id],
                set_=values,
                where=PlanMonthAnnouncementRow.plan_month < statement.excluded.plan_month,
            )
        )

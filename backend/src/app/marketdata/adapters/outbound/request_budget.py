"""SQLAlchemy `RequestBudget`: one atomic upsert per call, committed on its own.

The count must survive a restart and must not wait for any other transaction, so each call opens
its own short transaction on the session factory.
"""

from datetime import date

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.tables import RequestBudgetRow

DEFAULT_DAILY_BUDGET = 500


class SqlRequestBudget:
    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], limit: int = DEFAULT_DAILY_BUDGET
    ) -> None:
        self._session_factory = session_factory
        self._limit = limit

    async def try_consume(self, day: date) -> bool:
        """Insert the day with one call, or add one while fewer than `limit` are used.

        The conditional update takes the row lock, so concurrent callers count one by one."""
        stmt = insert(RequestBudgetRow).values(day=day, calls_used=1)
        stmt = stmt.on_conflict_do_update(
            index_elements=[RequestBudgetRow.day],
            set_={"calls_used": RequestBudgetRow.calls_used + 1},
            where=RequestBudgetRow.calls_used < self._limit,
        ).returning(RequestBudgetRow.calls_used)
        async with self._session_factory() as session, session.begin():
            return await session.scalar(stmt) is not None

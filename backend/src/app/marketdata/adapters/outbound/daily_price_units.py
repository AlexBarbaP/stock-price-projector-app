"""SQLAlchemy `DailyPriceUnits`: one database transaction per scope, outbox included."""

from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.job_runs import SqlJobRunRepository
from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.adapters.outbound.settings import SqlMarketDataSettingsRepository
from app.marketdata.adapters.outbound.symbol_reader import SqlSymbolReader
from app.marketdata.application.ports.outbound.daily_price_units import DailyPriceScope
from app.platform.events.outbox import OutboxEventPublisher


class SqlDailyPriceUnits:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        on_commit: Callable[[], None],
    ) -> None:
        self._session_factory = session_factory
        self._on_commit = on_commit

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[DailyPriceScope]:
        async with self._session_factory() as session, session.begin():
            yield DailyPriceScope(
                SqlSymbolReader(session),
                SqlPriceStore(session),
                SqlJobRunRepository(session),
                SqlMarketDataSettingsRepository(session),
                OutboxEventPublisher(session, "marketdata", self._on_commit),
            )

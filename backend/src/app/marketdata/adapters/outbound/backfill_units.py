"""SQLAlchemy `BackfillUnits`: one database transaction per scope, outbox included."""

from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.adapters.outbound.settings import SqlMarketDataSettingsRepository
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.ports.outbound.backfill_units import BackfillScope
from app.platform.events.outbox import OutboxEventPublisher


class SqlBackfillUnits:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        on_commit: Callable[[], None],
    ) -> None:
        self._session_factory = session_factory
        self._on_commit = on_commit

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[BackfillScope]:
        async with self._session_factory() as session, session.begin():
            yield BackfillScope(
                SqlSymbolRepository(session),
                SqlPriceStore(session),
                OutboxEventPublisher(session, "marketdata", self._on_commit),
                SqlMarketDataSettingsRepository(session),
            )

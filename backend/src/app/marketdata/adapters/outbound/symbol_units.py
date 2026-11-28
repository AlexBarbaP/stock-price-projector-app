"""SQLAlchemy `SymbolUnits`: one database transaction per scope."""

from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.symbol_reader import SqlSymbolReader
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.ports.outbound.symbol_read_units import SymbolReadScope
from app.marketdata.application.ports.outbound.symbol_units import SymbolScope
from app.platform.events.outbox import OutboxEventPublisher


def _no_wake_up() -> None:
    return None


class SqlSymbolUnits:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        on_commit: Callable[[], None] = _no_wake_up,
    ) -> None:
        self._session_factory = session_factory
        self._on_commit = on_commit

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[SymbolScope]:
        async with self._session_factory() as session, session.begin():
            yield SymbolScope(
                SqlSymbolRepository(session),
                SqlSymbolReader(session),
                OutboxEventPublisher(session, "marketdata", self._on_commit),
            )


class SqlSymbolReadUnits:
    """One read transaction per scope; nothing is written, so no repository or publisher."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[SymbolReadScope]:
        async with self._session_factory() as session, session.begin():
            yield SymbolReadScope(SqlSymbolReader(session))

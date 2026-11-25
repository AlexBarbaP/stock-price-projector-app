"""SQLAlchemy `QuoteUnits`: one database transaction per scope."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.quotes import SqlPriceReader, SqlQuoteStore
from app.marketdata.adapters.outbound.settings import SqlMarketDataSettingsRepository
from app.marketdata.adapters.outbound.symbol_reader import SqlSymbolReader
from app.marketdata.application.ports.outbound.quote_units import QuoteScope


class SqlQuoteUnits:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[QuoteScope]:
        async with self._session_factory() as session, session.begin():
            yield QuoteScope(
                SqlSymbolReader(session),
                SqlQuoteStore(session),
                SqlPriceReader(session),
                SqlMarketDataSettingsRepository(session),
            )

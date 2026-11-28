"""SQLAlchemy `SuggestUnits`: one database transaction per scope."""

from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.portfolio.adapters.outbound.imports import SqlImportRepository
from app.portfolio.adapters.outbound.product_mappings import SqlProductMappingRepository
from app.portfolio.application.ports.outbound.broker_statement_parser import (
    BrokerStatementParser,
)
from app.portfolio.application.ports.outbound.suggest_units import SuggestScope
from app.portfolio.application.ports.outbound.symbol_lookup import SymbolLookup
from app.portfolio.application.product_matcher import ProductMatcher


class SqlSuggestUnits:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        parsers: Sequence[BrokerStatementParser],
        lookup: SymbolLookup,
    ) -> None:
        self._session_factory = session_factory
        self._parsers = parsers
        self._lookup = lookup

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[SuggestScope]:
        async with self._session_factory() as session, session.begin():
            yield SuggestScope(
                SqlImportRepository(session),
                ProductMatcher(self._parsers, self._lookup, SqlProductMappingRepository(session)),
            )

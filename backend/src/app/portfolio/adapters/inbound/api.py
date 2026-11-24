"""The portfolio module's published interface, backed by its own database transactions."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.portfolio.adapters.outbound.symbol_references import SqlSymbolReferences
from app.portfolio.application.queries.symbol_in_use import SymbolInUse
from app.shared_kernel.symbol_id import SymbolId


class SqlPortfolioApi:
    """`PortfolioApi`: each call runs in a fresh transaction of its own."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def symbol_in_use(self, symbol_id: SymbolId) -> bool:
        async with self._session_factory() as session, session.begin():
            return await SymbolInUse(SqlSymbolReferences(session))(symbol_id)

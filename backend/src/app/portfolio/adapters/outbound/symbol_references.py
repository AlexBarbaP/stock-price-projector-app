"""SQLAlchemy `SymbolReferences` on the caller's session."""

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.portfolio.adapters.outbound.tables import TransactionTable
from app.shared_kernel.symbol_id import SymbolId


class SqlSymbolReferences:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def any_for(self, symbol_id: SymbolId) -> bool:
        found = await self._session.scalar(
            select(exists().where(TransactionTable.symbol_id == symbol_id.value))
        )
        return bool(found)

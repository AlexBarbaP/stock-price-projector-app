"""SQLAlchemy `SymbolRepository` on the caller's session. Never commits."""

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import SymbolRow
from app.marketdata.application.errors import SymbolAlreadyAddedError
from app.marketdata.domain.symbol import Symbol
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


class SqlSymbolRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, symbol: Symbol) -> None:
        row = SymbolRow(
            id=symbol.symbol_id.value,
            isin=symbol.isin.value,
            exchange=symbol.exchange,
            ticker=symbol.ticker,
            name=symbol.name,
            currency=symbol.currency.code,
            first_trading_date=symbol.first_trading_date,
            backfill_state=symbol.backfill_state.value,
            backfill_finished_at=symbol.backfill_finished_at,
        )
        try:
            # A savepoint keeps the request's transaction usable when the insert loses a race.
            async with self._session.begin_nested():
                self._session.add(row)
        except IntegrityError as e:
            raise SymbolAlreadyAddedError from e

    async def listing_exists(self, isin: ISIN, exchange: str, ticker: str) -> bool:
        found = await self._session.scalar(
            select(SymbolRow.id).where(
                SymbolRow.isin == isin.value,
                SymbolRow.exchange == exchange,
                SymbolRow.ticker == ticker,
            )
        )
        return found is not None

    async def delete(self, symbol_id: SymbolId) -> bool:
        deleted = await self._session.scalars(
            delete(SymbolRow).where(SymbolRow.id == symbol_id.value).returning(SymbolRow.id)
        )
        return deleted.first() is not None

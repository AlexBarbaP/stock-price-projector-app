"""SQLAlchemy `QuoteStore` and `PriceReader` on the caller's session. Never commit."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Time, delete, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import PriceDailyRow, QuoteRow, SymbolRow
from app.marketdata.application.ports.outbound.price_reader import PriceReading
from app.marketdata.domain.latest_price import SESSION_CLOSE
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.marketdata.domain.symbol import EUR
from app.marketdata.domain.trading_calendar import AMSTERDAM
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_price
from app.shared_kernel.symbol_id import SymbolId


def _quote(price: Decimal, as_of: datetime, fetched_at: datetime) -> Quote:
    # Only EUR listings can be added (the Symbol invariant), so every quote is in EUR.
    return Quote(Money(price, EUR), as_of, fetched_at)


class SqlQuoteStore:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_many(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, Quote]:
        if not symbol_ids:
            return {}
        rows = await self._session.execute(
            select(QuoteRow.symbol_id, QuoteRow.price, QuoteRow.as_of, QuoteRow.fetched_at).where(
                QuoteRow.symbol_id.in_([i.value for i in symbol_ids])
            )
        )
        return {SymbolId(i): _quote(price, as_of, fetched) for i, price, as_of, fetched in rows}

    async def save_many(self, quotes: Mapping[SymbolId, Quote]) -> None:
        if not quotes:
            return
        stmt = insert(QuoteRow).values(
            [
                {
                    "symbol_id": symbol_id.value,
                    "price": round_price(quote.price.amount),
                    "as_of": quote.as_of,
                    "fetched_at": quote.fetched_at,
                }
                for symbol_id, quote in quotes.items()
            ]
        )
        await self._session.execute(
            stmt.on_conflict_do_update(
                index_elements=[QuoteRow.symbol_id],
                set_={
                    "price": stmt.excluded.price,
                    "as_of": stmt.excluded.as_of,
                    "fetched_at": stmt.excluded.fetched_at,
                },
            )
        )

    async def delete(self, symbol_id: SymbolId) -> None:
        await self._session.execute(delete(QuoteRow).where(QuoteRow.symbol_id == symbol_id.value))


class SqlPriceReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def readings(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, PriceReading]:
        if not symbol_ids:
            return {}
        wanted = [i.value for i in symbol_ids]
        # The last close per Symbol: the newest day, found through the (symbol_id, day) key.
        last_day = (
            select(PriceDailyRow.symbol_id, func.max(PriceDailyRow.day).label("day"))
            .where(PriceDailyRow.symbol_id.in_(wanted))
            .group_by(PriceDailyRow.symbol_id)
            .subquery()
        )
        close = (
            select(
                PriceDailyRow.symbol_id.label("symbol_id"),
                PriceDailyRow.day.label("day"),
                PriceDailyRow.adjusted_close.label("close"),
            )
            .join(
                last_day,
                (PriceDailyRow.symbol_id == last_day.c.symbol_id)
                & (PriceDailyRow.day == last_day.c.day),
            )
            .subquery()
        )
        quote = select(QuoteRow).where(QuoteRow.symbol_id.in_(wanted)).subquery()
        rows = await self._session.execute(
            select(
                func.coalesce(quote.c.symbol_id, close.c.symbol_id),
                quote.c.price,
                quote.c.as_of,
                quote.c.fetched_at,
                close.c.day,
                close.c.close,
            ).select_from(quote.outerjoin(close, quote.c.symbol_id == close.c.symbol_id, full=True))
        )
        found: dict[SymbolId, PriceReading] = {}
        for symbol_id, price, as_of, fetched_at, day, closing in rows:
            found[SymbolId(symbol_id)] = PriceReading(
                None if price is None else _quote(price, as_of, fetched_at),
                None if day is None else PriceBar(day, closing),
            )
        return found

    async def oldest_as_of(self) -> datetime | None:
        # A close counts as of the session close in Amsterdam (`newest` in the domain); the newer
        # of quote and close is `greatest` (it skips NULLs); the list age is the oldest of those.
        closes = (
            select(
                PriceDailyRow.symbol_id.label("symbol_id"),
                func.max(PriceDailyRow.day).label("day"),
            )
            .group_by(PriceDailyRow.symbol_id)
            .subquery()
        )
        closed_at = func.timezone(AMSTERDAM.key, closes.c.day + literal(SESSION_CLOSE, Time))
        newest_as_of = func.greatest(QuoteRow.as_of, closed_at)
        both = closes.outerjoin(QuoteRow, QuoteRow.symbol_id == closes.c.symbol_id, full=True)
        # Only registered Symbols count: a stray price row must not make the list look stale.
        stmt = select(func.min(newest_as_of)).select_from(
            both.join(
                SymbolRow,
                SymbolRow.id == func.coalesce(closes.c.symbol_id, QuoteRow.symbol_id),
            )
        )
        return (await self._session.execute(stmt)).scalar_one()

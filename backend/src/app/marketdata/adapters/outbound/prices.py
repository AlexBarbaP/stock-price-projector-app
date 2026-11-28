"""SQLAlchemy `PriceStore` on the caller's session. Never commits."""

from collections.abc import Mapping, Sequence
from datetime import date

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import PriceDailyRow, QuotedFillAttemptRow
from app.marketdata.domain.price import PriceBar
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.rounding import round_price
from app.shared_kernel.symbol_id import SymbolId

# asyncpg allows 32767 parameters per statement; four per row.
_ROWS_PER_STATEMENT = 8_000


class SqlPriceStore:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(self, symbol_id: SymbolId, bars: Sequence[PriceBar]) -> None:
        await self.upsert_many({symbol_id: bars})

    async def upsert_many(self, bars_by_symbol: Mapping[SymbolId, Sequence[PriceBar]]) -> None:
        # A repeated day within a Symbol's batch keeps its last bar (Postgres refuses two rows
        # for one key in a single statement); across batches the conflict clause replaces it.
        rows = [
            {
                "symbol_id": symbol_id.value,
                "day": day,
                "adjusted_close": round_price(bar.adjusted_close),
                "quoted_close": None if bar.quoted_close is None else round_price(bar.quoted_close),
            }
            for symbol_id, bars in bars_by_symbol.items()
            for day, bar in {bar.day: bar for bar in bars}.items()
        ]
        for start in range(0, len(rows), _ROWS_PER_STATEMENT):
            stmt = insert(PriceDailyRow).values(rows[start : start + _ROWS_PER_STATEMENT])
            await self._session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[PriceDailyRow.symbol_id, PriceDailyRow.day],
                    set_={
                        "adjusted_close": stmt.excluded.adjusted_close,
                        # A quoted price never changes afterwards: a bar without one keeps it.
                        "quoted_close": func.coalesce(
                            stmt.excluded.quoted_close, PriceDailyRow.quoted_close
                        ),
                    },
                )
            )

    async def last_days(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, date]:
        if not symbol_ids:
            return {}
        result = await self._session.execute(
            select(PriceDailyRow.symbol_id, func.max(PriceDailyRow.day))
            .where(PriceDailyRow.symbol_id.in_([i.value for i in symbol_ids]))
            .group_by(PriceDailyRow.symbol_id)
        )
        return {SymbolId(symbol_id): day for symbol_id, day in result}

    async def stamps(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, tuple[date, date, int]]:
        """(first day, last day, row count) per Symbol with rows, in one aggregate query."""
        if not symbol_ids:
            return {}
        result = await self._session.execute(
            select(
                PriceDailyRow.symbol_id,
                func.min(PriceDailyRow.day),
                func.max(PriceDailyRow.day),
                func.count(),
            )
            .where(PriceDailyRow.symbol_id.in_([i.value for i in symbol_ids]))
            .group_by(PriceDailyRow.symbol_id)
        )
        return {
            SymbolId(symbol_id): (first, last, count) for symbol_id, first, last, count in result
        }

    async def symbols_lacking_quoted_closes(self) -> Sequence[SymbolId]:
        result = await self._session.execute(
            select(PriceDailyRow.symbol_id)
            .outerjoin(
                QuotedFillAttemptRow, QuotedFillAttemptRow.symbol_id == PriceDailyRow.symbol_id
            )
            .where(
                PriceDailyRow.quoted_close.is_(None),
                or_(
                    QuotedFillAttemptRow.through_day.is_(None),
                    PriceDailyRow.day > QuotedFillAttemptRow.through_day,
                ),
            )
            .distinct()
            .order_by(PriceDailyRow.symbol_id)
        )
        return [SymbolId(symbol_id) for symbol_id in result.scalars()]

    async def mark_quoted_fill_attempted(self, symbol_id: SymbolId, through: date) -> None:
        stmt = insert(QuotedFillAttemptRow).values(symbol_id=symbol_id.value, through_day=through)
        await self._session.execute(
            stmt.on_conflict_do_update(
                index_elements=[QuotedFillAttemptRow.symbol_id],
                set_={
                    "through_day": func.greatest(
                        stmt.excluded.through_day, QuotedFillAttemptRow.through_day
                    )
                },
            )
        )

    async def delete_all(self, symbol_id: SymbolId) -> None:
        await self._session.execute(
            delete(PriceDailyRow).where(PriceDailyRow.symbol_id == symbol_id.value)
        )
        await self._session.execute(
            delete(QuotedFillAttemptRow).where(QuotedFillAttemptRow.symbol_id == symbol_id.value)
        )

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, list[PriceBar]]:
        if not symbol_ids:
            return {}
        result = await self._session.execute(
            select(
                PriceDailyRow.symbol_id,
                PriceDailyRow.day,
                PriceDailyRow.adjusted_close,
                PriceDailyRow.quoted_close,
            )
            .where(
                PriceDailyRow.symbol_id.in_([i.value for i in symbol_ids]),
                PriceDailyRow.day >= period.start,
                PriceDailyRow.day <= period.end,
            )
            .order_by(PriceDailyRow.symbol_id, PriceDailyRow.day)
        )
        series: dict[SymbolId, list[PriceBar]] = {}
        for symbol_id, day, adjusted, quoted in result:
            series.setdefault(SymbolId(symbol_id), []).append(PriceBar(day, adjusted, quoted))
        return series

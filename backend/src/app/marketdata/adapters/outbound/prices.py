"""SQLAlchemy `PriceStore` on the caller's session. Never commits."""

from collections.abc import Mapping, Sequence
from decimal import ROUND_HALF_EVEN, Decimal

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import PriceDailyRow
from app.marketdata.domain.price import PriceBar
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId

_FOUR_DP = Decimal("0.0001")
# asyncpg allows 32767 parameters per statement; three per row.
_ROWS_PER_STATEMENT = 10_000


class SqlPriceStore:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(self, symbol_id: SymbolId, bars: Sequence[PriceBar]) -> None:
        # A repeated day within the batch keeps its last close (Postgres refuses two rows for one
        # key in a single statement); across batches the conflict clause replaces the close.
        latest = {bar.day: bar.adjusted_close for bar in bars}
        rows = [
            {
                "symbol_id": symbol_id.value,
                "day": day,
                "adjusted_close": close.quantize(_FOUR_DP, rounding=ROUND_HALF_EVEN),
            }
            for day, close in latest.items()
        ]
        for start in range(0, len(rows), _ROWS_PER_STATEMENT):
            stmt = insert(PriceDailyRow).values(rows[start : start + _ROWS_PER_STATEMENT])
            await self._session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[PriceDailyRow.symbol_id, PriceDailyRow.day],
                    set_={"adjusted_close": stmt.excluded.adjusted_close},
                )
            )

    async def delete_all(self, symbol_id: SymbolId) -> None:
        await self._session.execute(
            delete(PriceDailyRow).where(PriceDailyRow.symbol_id == symbol_id.value)
        )

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, list[PriceBar]]:
        if not symbol_ids:
            return {}
        result = await self._session.execute(
            select(PriceDailyRow.symbol_id, PriceDailyRow.day, PriceDailyRow.adjusted_close)
            .where(
                PriceDailyRow.symbol_id.in_([i.value for i in symbol_ids]),
                PriceDailyRow.day >= period.start,
                PriceDailyRow.day <= period.end,
            )
            .order_by(PriceDailyRow.symbol_id, PriceDailyRow.day)
        )
        series: dict[SymbolId, list[PriceBar]] = {}
        for symbol_id, day, close in result:
            series.setdefault(SymbolId(symbol_id), []).append(PriceBar(day, close))
        return series

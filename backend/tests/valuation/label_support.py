"""Test support for the label board: Symbols with prices straight in marketdata's tables."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.shared_kernel.symbol_id import SymbolId
from tests.portfolio.conftest import add_tracked_symbol
from tests.support.events import truncate_event_tables

ISINS = ["ZZTEST000004", "ZZTEST000012", "ZZTEST000020", "ZZTEST000038", "ZZTEST000046"]


def symbol(n: int) -> SymbolId:
    return SymbolId(UUID(int=0x1000 + n))


async def reset(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE marketdata.symbol, marketdata.price_daily,"
                " marketdata.quoted_fill_attempt, marketdata.outbox,"
                " marketdata.outbox_delivery, valuation.label_board, valuation.label_announcement,"
                " valuation.outbox,"
                " valuation.outbox_delivery, valuation.inbox, valuation.valuation_settings"
            )
        )
        await truncate_event_tables(conn)


async def add_symbol_with_prices(
    engine: AsyncEngine, n: int, slope: float | None = None
) -> SymbolId:
    """Every day of 2024 and 2025 rising `slope` a day (default grows with n) with a wobble."""
    symbol_id = await add_tracked_symbol(engine, symbol(n), ISINS[n], "XETR")
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                " SELECT :id, d::date,"
                " round((100 + :slope * (d::date - date '2024-01-01')"
                "        + 3 * sin((d::date - date '2024-01-01') / 7.0))::numeric, 4)"
                " FROM generate_series(date '2024-01-01', date '2025-12-31', interval '1 day') d"
            ),
            {"id": symbol_id.value, "slope": 0.05 * (n + 1) if slope is None else slope},
        )
    return symbol_id

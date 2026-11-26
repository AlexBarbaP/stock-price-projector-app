"""Query: the Baseline comparison per year with sales, latest first, paginated by year."""

import base64
import binascii
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.withdrawal.application.errors import InvalidCursorError
from app.withdrawal.application.ports.outbound.baseline_inputs import FirstCloseReader, SaleHistory
from app.withdrawal.application.recalculate_plan import owner_today
from app.withdrawal.domain.baseline_comparison import (
    BaselineComparison,
    SaleInYear,
    baseline_comparison,
)
from app.withdrawal.domain.withdrawal_year import MAX_YEAR, MIN_YEAR


class MissingCloseReason(StrEnum):
    NOT_YET = "not-yet"
    """The current month has no First trading-day close yet."""
    NO_CLOSE = "no-close"
    """A past month the stored prices do not cover."""


def missing_close_reason(year: int, month: int, today: date) -> MissingCloseReason:
    current = (year, month) == (today.year, today.month)
    return MissingCloseReason.NOT_YET if current else MissingCloseReason.NO_CLOSE


def encode_cursor(year: int) -> str:
    return base64.urlsafe_b64encode(str(year).encode()).decode()


def decode_cursor(cursor: str) -> int:
    try:
        year = int(base64.urlsafe_b64decode(cursor.encode()).decode())
    except (binascii.Error, UnicodeDecodeError, ValueError) as e:
        raise InvalidCursorError from e
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise InvalidCursorError
    return year


@dataclass(frozen=True, slots=True)
class BaselinePage:
    items: list[BaselineComparison]
    next_cursor: str | None
    today: date
    """The owner's date (Europe/Amsterdam) the comparisons were made on."""


class GetBaseline:
    def __init__(self, sales: SaleHistory, closes: FirstCloseReader, clock: Clock) -> None:
        self._sales = sales
        self._closes = closes
        self._clock = clock

    async def __call__(self, *, cursor: str | None, limit: int) -> BaselinePage:
        """Raises `InvalidCursorError` for a cursor this query did not produce."""
        before = None if cursor is None else decode_cursor(cursor)
        today = owner_today(self._clock)
        by_year: dict[int, list[SaleInYear]] = {}
        for sale in await self._sales.sales():
            if sale.day <= today:
                by_year.setdefault(sale.day.year, []).append(sale)
        years = sorted((y for y in by_year if before is None or y < before), reverse=True)
        page_years = years[:limit]
        if not page_years:
            return BaselinePage([], None, today)
        symbols = sorted({s.symbol_id for y in page_years for s in by_year[y]}, key=str)
        period = DateRange(date(page_years[-1], 1, 1), min(date(page_years[0], 12, 31), today))
        closes = await self._closes.first_closes(symbols, period)
        items: list[BaselineComparison] = []
        for year in page_years:
            comparison = baseline_comparison(
                year,
                by_year[year],
                {
                    s: {m: c for (y, m), c in by_month.items() if y == year}
                    for s, by_month in closes.items()
                },
                today=today,
            )
            if comparison is not None:
                items.append(comparison)
        has_more = len(years) > limit
        return BaselinePage(items, encode_cursor(page_years[-1]) if has_more else None, today)

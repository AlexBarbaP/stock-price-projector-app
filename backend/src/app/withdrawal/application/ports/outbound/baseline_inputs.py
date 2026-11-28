"""Outbound ports of the Baseline comparison: the owner's sells and the monthly closes."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.baseline_comparison import SaleInYear

type YearMonth = tuple[int, int]


class SaleHistory(Protocol):
    async def sales(self) -> Sequence[SaleInYear]:
        """Every recorded sell of every year, one batch call."""
        ...


class FirstCloseReader(Protocol):
    async def first_closes(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, Mapping[YearMonth, Money]]:
        """Each Symbol's First trading-day Quoted close per (year, month) in the period, one
        batch call. A month with no Quoted close is absent. Raises `CurrencyNotSupportedError`
        for a Symbol with closes quoted in another currency."""
        ...

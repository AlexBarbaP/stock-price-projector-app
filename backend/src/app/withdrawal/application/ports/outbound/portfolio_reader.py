"""Outbound port: what the plan reads from `portfolio` (adapter over `PortfolioApi`)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class HeldEtf:
    """One Holding: shares and value (shares x latest price, None while the price is missing)."""

    symbol_id: SymbolId
    shares: Decimal
    value: Money | None


class WithdrawalKind(StrEnum):
    SALE = "sale"
    DIVIDEND = "dividend"


@dataclass(frozen=True, slots=True)
class RecordedWithdrawal:
    """A sell (its net proceeds) or a dividend received, on its trade date."""

    trade_date: date
    kind: WithdrawalKind
    net_amount: Money


class PortfolioReader(Protocol):
    async def held_etfs(self) -> Sequence[HeldEtf]:
        """Every Holding, one batch call."""
        ...

    async def withdrawals(self, period: DateRange) -> Sequence[RecordedWithdrawal]:
        """The sells and dividends in the (inclusive) period, one batch call."""
        ...

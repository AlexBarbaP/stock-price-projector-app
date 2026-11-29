"""Outbound port: what the plan reads from `portfolio` (adapter over `PortfolioApi`)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class HeldEtf:
    """One Holding: shares and value (shares x latest price, None while the price is missing)."""

    symbol_id: SymbolId
    shares: Decimal
    value: Money | None
    price_as_of: datetime | None = None
    """When its Latest price was taken; None while the price is missing."""


class WithdrawalKind(StrEnum):
    SALE = "sale"
    DIVIDEND = "dividend"


@dataclass(frozen=True, slots=True)
class RecordedWithdrawal:
    """A sell (its net proceeds) or a dividend received, on its trade date."""

    trade_date: date
    kind: WithdrawalKind
    net_amount: Money


@dataclass(frozen=True, slots=True)
class RecordedSaleView:
    """A Recorded sale: a sell Transaction of the Withdrawal year (euro, stored scale)."""

    transaction_id: UUID
    trade_date: date
    symbol_id: SymbolId
    shares: Decimal
    fill_price: Decimal
    net_proceeds: Decimal


class PortfolioReader(Protocol):
    async def held_etfs(self) -> Sequence[HeldEtf]:
        """Every Holding, one batch call."""
        ...

    async def withdrawals(self, period: DateRange) -> Sequence[RecordedWithdrawal]:
        """The sells and dividends in the (inclusive) period, one batch call."""
        ...

    async def recorded_sales(self, period: DateRange) -> Sequence[RecordedSaleView]:
        """The sells in the (inclusive) period, by trade date, one batch call."""
        ...

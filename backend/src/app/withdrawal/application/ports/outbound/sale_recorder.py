"""Outbound port: record a sell in the portfolio (adapter over `PortfolioApi.record_sell`)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class SaleToRecord:
    """A sell as the owner entered it; price per share and fees in euro."""

    symbol_id: SymbolId
    trade_date: date
    quantity: Decimal
    price: Decimal
    fees: Decimal


class SaleRecorder(Protocol):
    async def record(self, sale: SaleToRecord) -> None:
        """Raises `SaleRefusedError` when the portfolio refuses; nothing is stored then."""
        ...

"""Application errors of the withdrawal module."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.shared_kernel.currency import Currency
from app.shared_kernel.symbol_id import SymbolId


class SaleRefusal(StrEnum):
    OVERSELL = "oversell"
    UNKNOWN_SYMBOL = "unknown-symbol"
    INVALID = "invalid"
    CONFLICT = "conflict"


class InvalidCursorError(ValueError):
    """A history cursor this API did not produce."""


class PlanSnapshotNotFoundError(LookupError):
    """No Plan snapshot has this id."""


class CurrencyNotSupportedError(Exception):
    """A Symbol's Quoted closes are not in EUR, the only currency the Baseline handles."""

    def __init__(self, symbol_id: SymbolId, currency: Currency) -> None:
        super().__init__(f"{symbol_id} is quoted in {currency}")
        self.symbol_id = symbol_id
        self.currency = currency


@dataclass(frozen=True, slots=True)
class Oversell:
    """What the portfolio held on the trade date against what the sale asked for."""

    held: Decimal
    requested: Decimal
    trade_date: date


class SaleRefusedError(Exception):
    """The portfolio refused the sale; nothing was recorded. The message is the portfolio's own.
    `field` names the request field at fault for an invalid sale; `oversell` is set for an
    oversell."""

    def __init__(
        self,
        message: str,
        *,
        kind: SaleRefusal,
        field: str | None = None,
        oversell: Oversell | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.field = field
        self.oversell = oversell

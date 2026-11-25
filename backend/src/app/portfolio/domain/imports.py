"""Import: one uploaded broker file between preview and confirm (spec 05).

It keeps what the parser made of the file (Parsed rows, Ignored rows, Row errors), never the file.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money

IMPORT_EXPIRY = timedelta(hours=24)
"""How long an unconfirmed Import lives (Import expiry)."""


class ImportFormat(StrEnum):
    DEGIRO_TRANSACTIONS = "degiro-transactions"
    DEGIRO_ACCOUNT = "degiro-account"
    IBKR_FLEX = "ibkr-flex"


class RowKind(StrEnum):
    BUY = "buy"
    SELL = "sell"
    FEE = "fee"
    DIVIDEND = "dividend"


@dataclass(frozen=True, slots=True)
class ParsedProduct:
    """The product as the broker names it."""

    name: str
    isin: str
    exchange_code: str
    currency: Currency


@dataclass(frozen=True, slots=True)
class ParsedRow:
    """One row of the file read as a transaction to be. `product` is None for an account-level
    fee. Money is parsed straight from text, never through a float."""

    kind: RowKind
    trade_date: date
    product: ParsedProduct | None
    quantity: Decimal | None
    price: Money | None
    amount: Money
    fees: Money
    fingerprint: str
    source: TransactionSource


@dataclass(frozen=True, slots=True)
class IgnoredRow:
    """A row of a kind that is not a wallet transaction; it does not block confirm."""

    line: int
    reason: str


@dataclass(frozen=True, slots=True)
class RowError:
    """A row that could not be read."""

    line: int
    reason: str


@dataclass(frozen=True, slots=True)
class ParseResult:
    rows: tuple[ParsedRow, ...]
    ignored: tuple[IgnoredRow, ...]
    errors: tuple[RowError, ...]


@dataclass(frozen=True, slots=True)
class Confirmability:
    can_confirm: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Import:
    import_id: UUID
    format: ImportFormat
    rows: tuple[ParsedRow, ...]
    ignored: tuple[IgnoredRow, ...]
    errors: tuple[RowError, ...]
    created_at: datetime
    expires_at: datetime

    def __post_init__(self) -> None:
        if self.expires_at <= self.created_at:
            raise InvalidValueError("An Import must expire after it is created.")

    @classmethod
    def start(
        cls, import_id: UUID, format: ImportFormat, result: ParseResult, now: datetime
    ) -> Import:
        return cls(
            import_id, format, result.rows, result.ignored, result.errors, now, now + IMPORT_EXPIRY
        )

    def is_expired(self, now: datetime) -> bool:
        return now >= self.expires_at

    def ensure_live(self, now: datetime) -> None:
        """Every action starts here. Raises `ImportExpiredError` once the Import has expired."""
        if self.is_expired(now):
            raise ImportExpiredError(self.import_id)

    def confirmability(self, now: datetime) -> Confirmability:
        """Whether confirm is allowed, and the reasons when it is not."""
        self.ensure_live(now)
        reasons: list[str] = []
        if self.errors:
            reasons.append(f"{len(self.errors)} row(s) in the file could not be read.")
        return Confirmability(not reasons, tuple(reasons))

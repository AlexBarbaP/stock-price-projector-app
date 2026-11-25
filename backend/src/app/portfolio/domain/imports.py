"""Import: one uploaded broker file between preview and confirm (spec 05).

It keeps what the parser made of the file (Parsed rows, Ignored rows, Row errors), never the file.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID

from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money

EUR = Currency("EUR")

if TYPE_CHECKING:
    from app.portfolio.domain.product_matching import ProductMatch

IMPORT_EXPIRY = timedelta(hours=24)
"""How long an unconfirmed Import lives (Import expiry)."""


class ImportFormat(StrEnum):
    DEGIRO_TRANSACTIONS = "degiro-transactions"
    DEGIRO_ACCOUNT = "degiro-account"
    IBKR_FLEX = "ibkr-flex"

    @property
    def source(self) -> TransactionSource:
        """The source every Transaction imported from this format carries."""
        if self is ImportFormat.IBKR_FLEX:
            return TransactionSource.IBKR_IMPORT
        return TransactionSource.DEGIRO_IMPORT


class RowKind(StrEnum):
    BUY = "buy"
    SELL = "sell"
    FEE = "fee"
    DIVIDEND = "dividend"


class RowStatus(StrEnum):
    """Whether confirm writes a Parsed row (`new`) or skips it (`duplicate`)."""

    NEW = "new"
    DUPLICATE = "duplicate"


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
class ImportProduct:
    """A Product of an Import: the broker's product as one source names it."""

    source: TransactionSource
    product: ParsedProduct

    @property
    def product_key(self) -> str:
        """Identifies the Product inside an Import (the URL key)."""
        return f"{self.product.isin}:{self.product.exchange_code}"

    @property
    def is_eur(self) -> bool:
        return self.product.currency == EUR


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

    def products(self) -> tuple[ImportProduct, ...]:
        """Each distinct Product of the rows (source, ISIN, broker exchange code), in file order."""
        seen: dict[str, ImportProduct] = {}
        for row in self.rows:
            if row.product is not None:
                item = ImportProduct(row.source, row.product)
                seen.setdefault(item.product_key, item)
        return tuple(seen.values())

    def references(self) -> tuple[tuple[TransactionSource, str], ...]:
        """(source, fingerprint) of every row: the external references confirm would store."""
        return tuple(dict.fromkeys((row.source, row.fingerprint) for row in self.rows))

    def row_statuses(
        self, stored: Collection[tuple[TransactionSource, str]]
    ) -> tuple[RowStatus, ...]:
        """Per row, in order: a duplicate when a Transaction already carries its source and
        fingerprint, or when an earlier row of this file has the same ones (Grill Decision 6)."""
        seen = set(stored)
        statuses: list[RowStatus] = []
        for row in self.rows:
            key = (row.source, row.fingerprint)
            statuses.append(RowStatus.DUPLICATE if key in seen else RowStatus.NEW)
            seen.add(key)
        return tuple(statuses)

    def confirmability(self, now: datetime, matches: Sequence[ProductMatch]) -> Confirmability:
        """Whether confirm is allowed, and the reasons when it is not."""
        self.ensure_live(now)
        reasons: list[str] = []
        if self.errors:
            reasons.append(f"{len(self.errors)} row(s) in the file could not be read.")
        reasons.extend(m.reason for m in matches if m.reason is not None)
        return Confirmability(not reasons, tuple(reasons))

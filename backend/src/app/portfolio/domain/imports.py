"""Import: one uploaded broker file between preview and confirm (spec 05).

It keeps what the parser made of the file (Parsed rows, Ignored rows, Row errors), never the file.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.transaction import EUR, TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money, round_price, round_quantity

NUL = "\x00"
"""Postgres stores no NUL in text, so no NUL from a file may reach a stored Import."""

MAX_MAGNITUDE = Decimal(10) ** 12
"""A quantity, price or amount at or above this is refused: no real one comes near it, and a
larger one could overflow the decimal context when rounded or multiplied (ADR 0004)."""

NOTHING_NEW = "Nothing new to import."
"""The reason an Import with no `new` row cannot be confirmed."""

IMPORT_EXPIRY = timedelta(hours=24)
"""How long an unconfirmed Import lives (Import expiry)."""


class ImportFormat(StrEnum):
    DEGIRO_TRANSACTIONS = "degiro-transactions"
    DEGIRO_ACCOUNT = "degiro-account"
    IBKR_FLEX = "ibkr-flex"

    @property
    def source(self) -> TransactionSource:
        """The source every Transaction imported from this format carries. A new format must
        name its own: no default (pyright checks the match is exhaustive)."""
        match self:
            case ImportFormat.DEGIRO_TRANSACTIONS | ImportFormat.DEGIRO_ACCOUNT:
                return TransactionSource.DEGIRO_IMPORT
            case ImportFormat.IBKR_FLEX:
                return TransactionSource.IBKR_IMPORT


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
    isin: ISIN
    exchange_code: str
    currency: Currency

    def __post_init__(self) -> None:
        # Runtime guard for parsers that bypass the type hints.
        if not isinstance(self.isin, ISIN):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise InvalidValueError("A product's ISIN must be a checked ISIN.")


@dataclass(frozen=True, slots=True)
class ParsedRow:
    """One row of the file read as a transaction to be. Money is parsed straight from text, never
    through a float.

    Sign convention (spec 04's Transaction rules): every value is a positive magnitude and the
    kind gives the direction. A parser converts the broker's signs (DEGIRO's "-2,00" fee, a
    negative buy total) before building the row.

    - buy and sell: a product, a quantity above zero, a price above zero, fees of zero or more.
      The amount is informational. The price and the amount share one currency; the fees may
      be in another (DEGIRO charges EUR fees on a trade in USD).
    - fee: no quantity and no price, an amount above zero, fees of exactly zero. The product is
      None for an account-level fee.
    - dividend: as a fee, and a product.

    A row that breaks this raises `InvalidValueError` (the reason does not repeat the `line`);
    a parser turns that into a Row error, so the preview cannot confirm.

    `line` is the file line, from 1, counted from the file's first line, header included.
    """

    kind: RowKind
    trade_date: date
    product: ParsedProduct | None
    quantity: Decimal | None
    price: Money | None
    amount: Money
    fees: Money
    fingerprint: str
    source: TransactionSource
    line: int

    def __post_init__(self) -> None:
        self._check_types()
        if self.line < 1:
            raise InvalidValueError("A line counts from 1.")
        if any(NUL in text for text in self._texts()):
            raise self._refuse("The row holds a NUL character.")
        self._check_numbers()
        if self.kind in (RowKind.BUY, RowKind.SELL):
            self._check_trade()
        else:
            self._check_cash()

    def _check_types(self) -> None:
        """A runtime guard for parsers that bypass the type hints."""
        expected: tuple[tuple[str, object, type | tuple[type, ...]], ...] = (
            ("kind", self.kind, RowKind),
            ("trade date", self.trade_date, date),
            ("product", self.product, (ParsedProduct, type(None))),
            ("quantity", self.quantity, (Decimal, type(None))),
            ("price", self.price, (Money, type(None))),
            ("amount", self.amount, Money),
            ("fees", self.fees, Money),
            ("fingerprint", self.fingerprint, str),
            ("source", self.source, TransactionSource),
            ("line", self.line, int),
        )
        for name, value, kind in expected:
            if not isinstance(value, kind) or isinstance(value, bool):  # pyright: ignore[reportUnnecessaryIsInstance] -- callers may bypass the hints
                raise self._refuse(f"The {name} has the wrong type.")

    def _check_numbers(self) -> None:
        money = [m.amount for m in (self.price, self.amount, self.fees) if m is not None]
        numbers = money if self.quantity is None else [self.quantity, *money]
        if not all(n.is_finite() for n in numbers):
            raise self._refuse("A number is not finite.")
        if any(abs(n) >= MAX_MAGNITUDE for n in numbers):
            raise self._refuse("A number is too large.")

    def _texts(self) -> tuple[str, ...]:
        p = self.product
        product = () if p is None else (p.name, p.exchange_code)
        return (self.fingerprint, *product)

    def _refuse(self, message: str) -> InvalidValueError:
        return InvalidValueError(message)

    def _check_trade(self) -> None:
        if self.product is None:
            raise self._refuse(f"A {self.kind} needs a product.")
        if self.price is not None and self.price.currency != self.amount.currency:
            raise self._refuse("The price and the amount are in different currencies.")
        if self.quantity is None or round_quantity(self.quantity) <= 0:
            raise self._refuse(f"A {self.kind} needs a quantity above zero.")
        if self.price is None or round_price(self.price.amount) <= 0:
            raise self._refuse(f"A {self.kind} needs a price above zero.")
        if round_money(self.fees.amount) < 0:
            raise self._refuse("The fees cannot be negative.")

    def _check_cash(self) -> None:
        if self.kind is RowKind.DIVIDEND and self.product is None:
            raise self._refuse("A dividend needs a product.")
        if self.quantity is not None or self.price is not None:
            raise self._refuse(f"A {self.kind} has no quantity or price.")
        if round_money(self.amount.amount) <= 0:
            raise self._refuse(f"A {self.kind} needs an amount above zero.")
        if round_money(self.fees.amount) != 0:
            raise self._refuse(f"A {self.kind} has no separate fees.")


@dataclass(frozen=True, slots=True)
class ImportProduct:
    """A Product of an Import: the broker's product as one source names it."""

    source: TransactionSource
    product: ParsedProduct

    @property
    def product_key(self) -> str:
        """Identifies the Product inside an Import (the URL key)."""
        return f"{self.product.isin.value}:{self.product.exchange_code}"

    @property
    def is_eur(self) -> bool:
        return self.product.currency == EUR


@dataclass(frozen=True, slots=True)
class IgnoredRow:
    """A row of a kind that is not a wallet transaction; it does not block confirm."""

    line: int
    reason: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "reason", _without_nul(self.reason))


@dataclass(frozen=True, slots=True)
class RowError:
    """A row that could not be read. A reason may quote a cell; a NUL in it is shown as U+FFFD.
    `raw` is the file line as found (`quote_lines` sets it), cut to `MAX_RAW_LENGTH`."""

    line: int
    reason: str
    raw: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "reason", _without_nul(self.reason))
        if self.raw is not None:
            object.__setattr__(self, "raw", _without_nul(self.raw)[:MAX_RAW_LENGTH])


_LINE_BREAK = re.compile(r"\r\n|\r|\n")

MAX_RAW_LENGTH = 1000
"""The most characters of an unreadable line an Import keeps; a line can be the whole file."""


def quote_lines(result: ParseResult, content: str) -> ParseResult:
    """The result with each Row error's `raw` set to its file line (a leading byte-order mark
    dropped; a line ends at LF, CR LF or CR, as the parsers count them). A line past the end
    of the file has none. A `raw` a parser already set (masked) is kept."""
    if not result.errors:
        return result
    lines = file_lines(content)
    errors = tuple(
        e if e.raw is not None else RowError(e.line, e.reason, line_at(lines, e.line))
        for e in result.errors
    )
    return ParseResult(result.rows, result.ignored, errors)


def file_lines(content: str) -> list[str]:
    """The lines of a file as the parsers count them (BOM dropped; LF, CR LF or CR)."""
    return _LINE_BREAK.split(content.removeprefix("\N{BYTE ORDER MARK}"))


def line_at(lines: list[str], line: int) -> str | None:
    """The 1-based `line`, or None past the end of the file."""
    return lines[line - 1] if 1 <= line <= len(lines) else None


def _without_nul(reason: str) -> str:
    return reason.replace(NUL, "\N{REPLACEMENT CHARACTER}")


def read_row(
    *,
    line: int,
    kind: RowKind,
    trade_date: date,
    product: ParsedProduct | None,
    quantity: Decimal | None,
    price: Money | None,
    amount: Money,
    fees: Money,
    fingerprint: str,
    source: TransactionSource,
) -> ParsedRow | RowError:
    """What a parser calls to build a row: a Parsed row, or the Row error naming `line` when the
    row breaks `ParsedRow`'s convention (so the preview cannot confirm). Values are checked after
    the rounding the confirm applies (ADR 0004). It never raises: a mistyped field, a NUL, or a
    non-finite or too large number (which could make rounding raise) is a Row error too."""
    try:
        return ParsedRow(
            kind=kind,
            trade_date=trade_date,
            product=product,
            quantity=quantity,
            price=price,
            amount=amount,
            fees=fees,
            fingerprint=fingerprint,
            source=source,
            line=line,
        )
    except InvalidValueError as e:
        return RowError(line, str(e))


@dataclass(frozen=True, slots=True)
class ParseResult:
    rows: tuple[ParsedRow, ...]
    ignored: tuple[IgnoredRow, ...]
    errors: tuple[RowError, ...]


class _WithReason(Protocol):
    """What confirmability needs of a product match (`ProductMatch` has it); a protocol, so
    this module does not import product matching, which builds on `ImportProduct`."""

    @property
    def reason(self) -> str | None: ...

    @property
    def product_key(self) -> str: ...


class ImportStep(StrEnum):
    """The Import steps where an Import blocker is resolved."""

    PREVIEW = "preview"
    MATCH = "match"
    DUPLICATES = "duplicates"


@dataclass(frozen=True, slots=True)
class ImportBlocker:
    """One reason an Import cannot be confirmed, and the step that resolves it."""

    step: ImportStep
    reason: str
    product_key: str | None = None
    """The Product the reason is about; None for a reason about rows or the whole Import."""


@dataclass(frozen=True, slots=True)
class ProductCounts:
    """A Product's Parsed rows in one Import: all of them, and how many are `new` or
    `duplicate`."""

    transactions: int
    new: int
    duplicate: int


@dataclass(frozen=True, slots=True)
class Confirmability:
    blockers: tuple[ImportBlocker, ...]

    @property
    def can_confirm(self) -> bool:
        return not self.blockers

    @property
    def reasons(self) -> tuple[str, ...]:
        return tuple(b.reason for b in self.blockers)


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
        if any(row.source is not self.format.source for row in self.rows):
            raise InvalidValueError(f"Every row of a {self.format} Import has its source.")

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

    def product_counts(self, statuses: Sequence[RowStatus]) -> dict[str, ProductCounts]:
        """Per Product key, its rows and their `new` and `duplicate` counts; `statuses` has one
        entry per row. Rows without a product (an account fee) count for none."""
        counts: dict[str, list[int]] = {}
        for row, status in zip(self.rows, statuses, strict=True):
            if row.product is None:
                continue
            key = ImportProduct(row.source, row.product).product_key
            tally = counts.setdefault(key, [0, 0])
            tally[0 if status is RowStatus.NEW else 1] += 1
        return {key: ProductCounts(new + dup, new, dup) for key, (new, dup) in counts.items()}

    def without_product_counts(self, statuses: Sequence[RowStatus]) -> ProductCounts:
        """The rows without a Product (an account fee), counted like a Product's rows; `statuses`
        has one entry per row. With `product_counts` they add up to every row."""
        new = duplicate = 0
        for row, status in zip(self.rows, statuses, strict=True):
            if row.product is None:
                new, duplicate = (
                    (new + 1, duplicate) if status is RowStatus.NEW else (new, duplicate + 1)
                )
        return ProductCounts(new + duplicate, new, duplicate)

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

    def confirmability(
        self,
        now: datetime,
        matches: Sequence[_WithReason],
        statuses: Sequence[RowStatus],
    ) -> Confirmability:
        """Whether confirm is allowed, and the reasons when it is not. `statuses` has one entry
        per row; an Import with no `new` row has nothing to confirm."""
        self.ensure_live(now)
        blockers: list[ImportBlocker] = []
        if self.errors:
            reason = f"{len(self.errors)} row(s) in the file could not be read."
            blockers.append(ImportBlocker(ImportStep.PREVIEW, reason))
        blockers.extend(
            ImportBlocker(ImportStep.MATCH, m.reason, m.product_key)
            for m in matches
            if m.reason is not None
        )
        blockers.extend(
            ImportBlocker(ImportStep.MATCH, _non_eur_reason(row))
            for row in self.rows
            if _has_non_eur_money(row)
        )
        if RowStatus.NEW not in statuses:
            blockers.append(ImportBlocker(ImportStep.DUPLICATES, NOTHING_NEW))
        return Confirmability(tuple(blockers))


def _has_non_eur_money(row: ParsedRow) -> bool:
    """A row of a non-EUR product is left to its product's reason: one reason, not one a row."""
    if row.product is not None and row.product.currency != EUR:
        return False
    return any(m.currency != EUR for m in (row.price, row.amount, row.fees) if m is not None)


def _non_eur_reason(row: ParsedRow) -> str:
    codes = sorted({m.currency.code for m in (row.price, row.amount, row.fees) if m is not None})
    others = ", ".join(code for code in codes if code != EUR.code)
    return f"Line {row.line}: amounts in {others}; only EUR amounts can be imported."

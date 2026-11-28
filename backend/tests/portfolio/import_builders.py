"""Test builders for Parsed rows and the import tests (fake data only).

Shared here so no test module imports another test module.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from app.portfolio.domain.imports import ParsedProduct, ParsedRow, RowKind
from app.portfolio.domain.transaction import EUR, TransactionSource
from app.shared_kernel import Currency, Money, SymbolId
from app.shared_kernel.isin import ISIN

START = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
LINE = 2


def sid(n: int) -> SymbolId:
    return SymbolId(UUID(f"00000000-0000-7000-8000-{n:012d}"))


def a_buy(fingerprint: str = "fp-1") -> ParsedRow:
    return ParsedRow(
        kind=RowKind.BUY,
        trade_date=date(2026, 11, 20),
        product=ParsedProduct("Fake World Fund", ISIN("ZZTEST000004"), "XET", EUR),
        quantity=Decimal("3.5"),
        price=Money(Decimal("100.1234"), EUR),
        amount=Money(Decimal("350.43"), EUR),
        fees=Money(Decimal("1.00"), EUR),
        fingerprint=fingerprint,
        source=TransactionSource.DEGIRO_IMPORT,
        line=LINE,
    )


def row(isin: str, code: str = "XET", currency: str = "EUR", fp: str = "fp") -> ParsedRow:
    """A buy of one share of the Product `isin` on the broker exchange `code`."""
    money = Currency(currency)
    return ParsedRow(
        kind=RowKind.BUY,
        trade_date=date(2026, 11, 20),
        product=ParsedProduct(f"Fake {isin}", ISIN(isin), code, money),
        quantity=Decimal("1"),
        price=Money(Decimal("10"), money),
        amount=Money(Decimal("10"), money),
        fees=Money(Decimal("0"), money),
        fingerprint=fp,
        source=TransactionSource.DEGIRO_IMPORT,
        line=LINE,
    )

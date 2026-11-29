"""ParsedRow's sign convention and file line (spec 05, S7; spec 04's Transaction rules)."""

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.portfolio.domain.imports import (
    IgnoredRow,
    Import,
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    ParseResult,
    RowError,
    RowKind,
    RowStatus,
    read_row,
)
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money

EUR = Currency("EUR")
PRODUCT = ParsedProduct("Fake Fund", ISIN("ZZTEST000004"), "XET", EUR)


def eur(amount: str) -> Money:
    return Money(Decimal(amount), EUR)


def a_buy() -> ParsedRow:
    return ParsedRow(
        kind=RowKind.BUY,
        trade_date=date(2026, 11, 20),
        product=PRODUCT,
        quantity=Decimal("2"),
        price=eur("10"),
        amount=eur("20"),
        fees=eur("1"),
        fingerprint="fp",
        source=TransactionSource.DEGIRO_IMPORT,
        line=37,
    )


def a_fee() -> ParsedRow:
    return replace(
        a_buy(), kind=RowKind.FEE, product=None, quantity=None, price=None, fees=eur("0")
    )


def a_dividend() -> ParsedRow:
    return replace(a_fee(), kind=RowKind.DIVIDEND, product=PRODUCT)


def test_the_conforming_rows_are_accepted():
    assert a_buy().line == 37
    assert a_fee().kind is RowKind.FEE
    assert a_dividend().product == PRODUCT
    assert replace(a_buy(), fees=eur("0")).fees.amount == 0


@pytest.mark.parametrize(
    "change",
    [
        {"quantity": None},
        {"quantity": Decimal("-2")},
        {"price": None},
        {"price": eur("0")},
        {"price": eur("-10")},
        {"fees": eur("-1")},
        {"product": None},
    ],
)
def test_a_trade_that_breaks_the_convention_is_refused(change: dict[str, object]):
    with pytest.raises(InvalidValueError, match=r"^(?!Line)"):
        replace(a_buy(), kind=RowKind.SELL, **change)  # pyright: ignore[reportArgumentType]


@pytest.mark.parametrize(
    "change",
    [
        {"amount": eur("-2.00")},
        {"amount": eur("0")},
        {"fees": eur("2")},
        {"quantity": Decimal("1")},
        {"price": eur("1")},
    ],
)
def test_a_signed_or_shaped_wrong_fee_is_refused(change: dict[str, object]):
    with pytest.raises(InvalidValueError, match=r"^(?!Line)"):
        replace(a_fee(), **change)  # pyright: ignore[reportArgumentType]


def test_a_dividend_needs_a_product():
    with pytest.raises(InvalidValueError, match="dividend needs a product"):
        replace(a_dividend(), product=None)


def test_a_line_counts_from_one():
    with pytest.raises(InvalidValueError):
        replace(a_buy(), line=0)


def test_a_signed_fee_row_becomes_a_row_error_and_the_preview_cannot_confirm():
    signed = read_row(
        line=12,
        kind=RowKind.FEE,
        trade_date=date(2026, 11, 20),
        product=None,
        quantity=None,
        price=None,
        amount=eur("-2.00"),
        fees=eur("0"),
        fingerprint="fp",
        source=TransactionSource.DEGIRO_IMPORT,
    )
    assert isinstance(signed, RowError)
    assert signed.line == 12
    assert not signed.reason.startswith("Line")

    now = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
    imp = Import.start(
        UUID(int=1),
        ImportFormat.DEGIRO_ACCOUNT,
        ParseResult(rows=(a_buy(),), ignored=(), errors=(signed,)),
        now,
    )
    assert not imp.confirmability(now, [], [RowStatus.NEW]).can_confirm


def test_a_conforming_row_is_returned_as_a_row():
    row = read_row(
        line=3,
        kind=RowKind.FEE,
        trade_date=date(2026, 11, 20),
        product=None,
        quantity=None,
        price=None,
        amount=eur("2.00"),
        fees=eur("0"),
        fingerprint="fp",
        source=TransactionSource.DEGIRO_IMPORT,
    )
    assert isinstance(row, ParsedRow)


@pytest.mark.parametrize(
    ("kind", "quantity", "price", "amount", "fees"),
    [
        (RowKind.FEE, None, None, "0.004", "0"),
        (RowKind.BUY, "0.0000004", "10", "20", "0"),
        (RowKind.BUY, "2", "0.00004", "20", "0"),
    ],
)
def test_a_value_that_rounds_to_zero_is_a_row_error(
    kind: RowKind, quantity: str | None, price: str | None, amount: str, fees: str
):
    row = read_row(
        line=5,
        kind=kind,
        trade_date=date(2026, 11, 20),
        product=PRODUCT if quantity else None,
        quantity=Decimal(quantity) if quantity else None,
        price=eur(price) if price else None,
        amount=eur(amount),
        fees=eur(fees),
        fingerprint="fp",
        source=TransactionSource.DEGIRO_IMPORT,
    )
    assert isinstance(row, RowError)
    assert row.line == 5
    assert not row.reason.startswith("Line")


def test_a_mistyped_field_is_a_row_error_not_an_exception():
    row = read_row(
        line=6,
        kind=RowKind.BUY,
        trade_date=date(2026, 11, 20),
        product=PRODUCT,
        quantity=1.5,  # pyright: ignore[reportArgumentType]
        price=eur("10"),
        amount=eur("15"),
        fees=eur("0"),
        fingerprint="fp",
        source=TransactionSource.DEGIRO_IMPORT,
    )
    assert isinstance(row, RowError)
    assert row.line == 6
    assert not row.reason.startswith("Line")


def test_a_reason_quoting_a_nul_from_the_file_shows_it_as_a_replacement_character():
    """Postgres stores no NUL in text: a reason that quotes a cell must not carry one."""
    assert RowError(4, "Unknown value: B\x00Y.").reason == "Unknown value: B\ufffdY."
    assert IgnoredRow(4, "Cash\x00 sweep.").reason == "Cash\ufffd sweep."


def _read_buy(**change: object) -> ParsedRow | RowError:
    fields: dict[str, object] = {
        "line": 8,
        "kind": RowKind.BUY,
        "trade_date": date(2026, 11, 20),
        "product": PRODUCT,
        "quantity": Decimal("2"),
        "price": eur("10"),
        "amount": eur("20"),
        "fees": eur("1"),
        "fingerprint": "fp",
        "source": TransactionSource.DEGIRO_IMPORT,
    } | change
    return read_row(**fields)  # pyright: ignore[reportArgumentType]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"quantity": Decimal("NaN")}, id="nan-quantity"),
        pytest.param({"quantity": Decimal("sNaN")}, id="signalling-nan-quantity"),
        pytest.param({"quantity": Decimal("Infinity")}, id="infinite-quantity"),
        pytest.param({"quantity": Decimal("1e22")}, id="quantity-beyond-the-rounding-context"),
        pytest.param({"quantity": Decimal("1e12")}, id="quantity-at-the-limit"),
        pytest.param({"price": eur("1e24")}, id="price-beyond-the-rounding-context"),
        pytest.param({"price": eur("1e12")}, id="price-at-the-limit"),
        pytest.param({"amount": eur("1e26")}, id="amount-beyond-the-rounding-context"),
        pytest.param({"fees": eur("1e12")}, id="fees-at-the-limit"),
    ],
)
def test_a_non_finite_or_huge_number_is_a_row_error_not_an_exception(change: dict[str, object]):
    row = _read_buy(**change)

    assert isinstance(row, RowError)
    assert row.line == 8


def test_a_number_just_below_the_limit_is_read():
    limit = Decimal(10) ** 12
    row = _read_buy(quantity=limit - 1, price=eur(str(limit - 1)), fees=eur("0"))

    assert isinstance(row, ParsedRow)


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"price": Decimal("10")}, id="price-not-money"),
        pytest.param({"amount": "20"}, id="amount-not-money"),
        pytest.param({"fees": 1}, id="fees-not-money"),
        pytest.param({"product": "Fake Fund"}, id="product-not-a-parsed-product"),
        pytest.param({"trade_date": "2026-11-20"}, id="date-not-a-date"),
        pytest.param({"fingerprint": 7}, id="fingerprint-not-text"),
        pytest.param({"kind": "buy"}, id="kind-not-a-row-kind"),
        pytest.param({"source": "degiro_import"}, id="source-not-a-transaction-source"),
    ],
)
def test_every_mistyped_field_is_a_row_error_not_an_exception(change: dict[str, object]):
    row = _read_buy(**change)

    assert isinstance(row, RowError)
    assert row.line == 8


@pytest.mark.parametrize(
    ("format", "source"),
    [
        (ImportFormat.DEGIRO_TRANSACTIONS, TransactionSource.DEGIRO_IMPORT),
        (ImportFormat.DEGIRO_ACCOUNT, TransactionSource.DEGIRO_IMPORT),
        (ImportFormat.IBKR_FLEX, TransactionSource.IBKR_IMPORT),
    ],
)
def test_each_format_names_the_source_its_transactions_carry(
    format: ImportFormat, source: TransactionSource
):
    assert format.source is source


def test_an_import_refuses_rows_from_another_source_than_its_format():
    """The `TransactionsImported` event takes its source from the format, so the rows must agree."""
    now = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
    degiro_row = ParseResult(rows=(a_buy(),), ignored=(), errors=())

    with pytest.raises(InvalidValueError):
        Import.start(UUID(int=1), ImportFormat.IBKR_FLEX, degiro_row, now)


def test_a_trade_whose_price_and_amount_are_in_different_currencies_is_a_row_error():
    """The preview shows one currency for the price and the amount; the fees carry their own."""
    row = _read_buy(amount=Money(Decimal("20"), Currency("USD")))

    assert isinstance(row, RowError)
    assert isinstance(_read_buy(fees=Money(Decimal("1"), Currency("USD"))), ParsedRow)


def test_a_parsed_product_carries_a_checked_isin_not_text():
    with pytest.raises(InvalidValueError):
        ParsedProduct("Fake Fund", "ZZTEST000004", "XET", EUR)  # pyright: ignore[reportArgumentType]

    assert PRODUCT.isin == ISIN("ZZTEST000004")

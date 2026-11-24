"""Transaction construction validates the fields each type needs (spec 04, GD 6, 15)."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from app.portfolio.domain.errors import InvalidTransactionError
from app.portfolio.domain.transaction import Transaction, TransactionSource, TransactionType
from app.shared_kernel import Currency, Money
from tests.portfolio.builders import SYMBOL, buy, dividend, eur, fee, sell

USD = Currency("USD")
DAY = date(2025, 1, 6)

BUY = buy(DAY, "3", "33.3333", fees="1")
SELL = sell(DAY, "3", "33.3333", fees="1")
DIVIDEND = dividend(DAY, "4.10")
FEE = fee(DAY, "2.50")


def test_a_trade_derives_its_amount_rounded_to_the_cent() -> None:
    # 3 x 33.3333 = 99.9999 -> €100.00; 0.5 x 0.0103 = 0.00515 -> €0.01.
    assert BUY.amount == eur("100.00")
    assert buy(DAY, "0.5", "0.0103").amount == eur("0.01")


@pytest.mark.parametrize(
    ("quantity", "price", "field"),
    [("1.0000001", "10", "quantity"), ("1", "10.00001", "price")],
)
def test_a_trade_beyond_its_stored_scale_is_refused(quantity: str, price: str, field: str) -> None:
    # Use cases round at the boundary (ADR 0004); the domain refuses what they let through,
    # so a stored row can never fail the amount check on reload.
    with pytest.raises(InvalidTransactionError) as refused:
        buy(DAY, quantity, price)

    assert refused.value.field == field


def test_a_trade_at_its_stored_scale_is_accepted_with_trailing_zeros() -> None:
    assert buy(DAY, "1.500000", "10.5000").quantity == Decimal("1.5")


def test_valid_transactions_of_every_type() -> None:
    assert (BUY.type, SELL.type, DIVIDEND.type, FEE.type) == (
        TransactionType.BUY,
        TransactionType.SELL,
        TransactionType.DIVIDEND,
        TransactionType.FEE,
    )
    assert replace(FEE, symbol_id=SYMBOL).symbol_id == SYMBOL
    assert replace(BUY, source=TransactionSource.DEGIRO_IMPORT, external_reference="d-1")


@pytest.mark.parametrize("base", [BUY, SELL], ids=["buy", "sell"])
@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"symbol_id": None}, "Symbol"),
        ({"quantity": None}, "quantity"),
        ({"price": None}, "price"),
        ({"quantity": Decimal(0)}, "quantity"),
        ({"quantity": Decimal("-1")}, "quantity"),
        ({"price": eur("0")}, "price"),
        ({"price": eur("-1")}, "price"),
        ({"fees": eur("-0.01")}, "fees"),
        ({"amount": eur("99.99")}, "amount"),
        ({"price": Money(Decimal("33.3333"), USD)}, "EUR"),
        ({"fees": Money(Decimal(1), USD)}, "EUR"),
        ({"amount": Money(Decimal(100), USD)}, "EUR"),
    ],
)
def test_trade_rules(base: Transaction, changes: dict[str, Any], reason: str) -> None:
    with pytest.raises(InvalidTransactionError, match=reason):
        replace(base, **changes)


@pytest.mark.parametrize(
    ("base", "changes", "reason"),
    [
        (DIVIDEND, {"symbol_id": None}, "Symbol"),
        (DIVIDEND, {"quantity": Decimal(1)}, "quantity"),
        (DIVIDEND, {"price": eur("1")}, "price"),
        (DIVIDEND, {"amount": eur("0")}, "amount"),
        (DIVIDEND, {"amount": eur("-1")}, "amount"),
        (DIVIDEND, {"fees": eur("0.10")}, "fees"),
        (DIVIDEND, {"amount": Money(Decimal("4.10"), USD)}, "EUR"),
        (FEE, {"quantity": Decimal(1)}, "quantity"),
        (FEE, {"price": eur("1")}, "price"),
        (FEE, {"amount": eur("0")}, "amount"),
        (FEE, {"fees": eur("0.10")}, "fees"),
        (FEE, {"fees": Money(Decimal(0), USD)}, "EUR"),
    ],
)
def test_dividend_and_fee_rules(base: Transaction, changes: dict[str, Any], reason: str) -> None:
    with pytest.raises(InvalidTransactionError, match=reason):
        replace(base, **changes)


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"external_reference": "x-1"}, "Manual"),
        ({"source": TransactionSource.IBKR_IMPORT, "external_reference": "  "}, "reference"),
    ],
)
def test_source_and_external_reference(changes: dict[str, Any], reason: str) -> None:
    with pytest.raises(InvalidTransactionError, match=reason):
        replace(BUY, **changes)

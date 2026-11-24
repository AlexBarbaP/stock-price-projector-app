"""Test builders for `portfolio` domain transactions (fake data only)."""

from datetime import date
from decimal import Decimal
from itertools import count
from uuid import UUID

from app.portfolio.domain.transaction import Transaction, TransactionSource, TransactionType
from app.shared_kernel import Currency, Money, SymbolId

EUR = Currency("EUR")
SYMBOL = SymbolId(UUID("00000000-0000-7000-8000-000000000001"))
OTHER_SYMBOL = SymbolId(UUID("00000000-0000-7000-8000-000000000002"))

_ids = count(1)


def eur(amount: str | int | Decimal) -> Money:
    return Money(Decimal(amount), EUR)


def next_id() -> UUID:
    return UUID(int=next(_ids))


def buy(
    on: date,
    quantity: str,
    price: str,
    fees: str = "0",
    symbol: SymbolId = SYMBOL,
    transaction_id: UUID | None = None,
) -> Transaction:
    return _trade(TransactionType.BUY, on, quantity, price, fees, symbol, transaction_id)


def sell(
    on: date,
    quantity: str,
    price: str,
    fees: str = "0",
    symbol: SymbolId = SYMBOL,
    transaction_id: UUID | None = None,
) -> Transaction:
    return _trade(TransactionType.SELL, on, quantity, price, fees, symbol, transaction_id)


def _trade(
    kind: TransactionType,
    on: date,
    quantity: str,
    price: str,
    fees: str,
    symbol: SymbolId,
    transaction_id: UUID | None,
) -> Transaction:
    return Transaction.trade(
        transaction_id=transaction_id or next_id(),
        type=kind,
        trade_date=on,
        symbol_id=symbol,
        quantity=Decimal(quantity),
        price=eur(price),
        fees=eur(fees),
        source=TransactionSource.MANUAL,
    )


def dividend(on: date, amount: str, symbol: SymbolId = SYMBOL) -> Transaction:
    return Transaction(
        transaction_id=next_id(),
        type=TransactionType.DIVIDEND,
        trade_date=on,
        symbol_id=symbol,
        quantity=None,
        price=None,
        amount=eur(amount),
        fees=eur(0),
        source=TransactionSource.MANUAL,
        external_reference=None,
    )


def fee(on: date, amount: str, symbol: SymbolId | None = None) -> Transaction:
    return Transaction(
        transaction_id=next_id(),
        type=TransactionType.FEE,
        trade_date=on,
        symbol_id=symbol,
        quantity=None,
        price=None,
        amount=eur(amount),
        fees=eur(0),
        source=TransactionSource.MANUAL,
        external_reference=None,
    )

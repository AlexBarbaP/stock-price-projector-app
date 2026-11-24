"""Transaction: one buy, sell, fee or dividend in the wallet (spec 04)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from app.portfolio.domain.errors import InvalidTransactionError
from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money, round_price, round_quantity
from app.shared_kernel.symbol_id import SymbolId

EUR = Currency("EUR")


class TransactionType(StrEnum):
    BUY = "buy"
    SELL = "sell"
    FEE = "fee"
    DIVIDEND = "dividend"


class TransactionSource(StrEnum):
    DEGIRO_IMPORT = "degiro_import"
    IBKR_IMPORT = "ibkr_import"
    MANUAL = "manual"


@dataclass(frozen=True, slots=True)
class Transaction:
    transaction_id: UUID
    type: TransactionType
    trade_date: date
    symbol_id: SymbolId | None
    quantity: Decimal | None
    price: Money | None
    amount: Money
    fees: Money
    source: TransactionSource
    external_reference: str | None

    def __post_init__(self) -> None:
        for label, money in (("amount", self.amount), ("fees", self.fees), ("price", self.price)):
            if money is not None and money.currency != EUR:
                raise InvalidTransactionError(f"The {label} must be in EUR.", label)
        if self.type in (TransactionType.BUY, TransactionType.SELL):
            self._check_trade()
        else:
            self._check_cash()
        self._check_source()

    def _check_trade(self) -> None:
        if self.symbol_id is None:
            raise InvalidTransactionError(f"A {self.type} needs a Symbol.", "symbol_id")
        if self.quantity is None or self.quantity <= 0:
            raise InvalidTransactionError(f"A {self.type} needs a quantity above zero.", "quantity")
        if self.price is None or self.price.amount <= 0:
            raise InvalidTransactionError(f"A {self.type} needs a price above zero.", "price")
        if self.quantity != round_quantity(self.quantity):
            raise InvalidTransactionError("The quantity has more than 6 decimals.", "quantity")
        if self.price.amount != round_price(self.price.amount):
            raise InvalidTransactionError("The price has more than 4 decimals.", "price")
        if self.fees.amount < 0:
            raise InvalidTransactionError("The fees cannot be negative.", "fees")
        if self.amount.amount != round_money(self.quantity * self.price.amount):
            raise InvalidTransactionError(
                "The amount must be quantity x price rounded to the cent."
            )

    def _check_cash(self) -> None:
        """Dividend (Symbol required) or fee (Symbol optional): an amount only."""
        if self.type is TransactionType.DIVIDEND and self.symbol_id is None:
            raise InvalidTransactionError("A dividend needs a Symbol.", "symbol_id")
        if self.quantity is not None:
            raise InvalidTransactionError(f"A {self.type} has no quantity.")
        if self.price is not None:
            raise InvalidTransactionError(f"A {self.type} has no price.")
        if self.amount.amount <= 0:
            raise InvalidTransactionError(f"A {self.type} needs an amount above zero.", "amount")
        if self.fees.amount != 0:
            raise InvalidTransactionError(f"A {self.type} has no separate fees.", "fees")

    def _check_source(self) -> None:
        if self.external_reference is None:
            return
        if self.source is TransactionSource.MANUAL:
            raise InvalidTransactionError("Manual transactions have no external reference.")
        if not self.external_reference.strip():
            raise InvalidTransactionError("An external reference cannot be blank.")

    @classmethod
    def trade(
        cls,
        *,
        transaction_id: UUID,
        type: TransactionType,
        trade_date: date,
        symbol_id: SymbolId,
        quantity: Decimal,
        price: Money,
        fees: Money,
        source: TransactionSource,
        external_reference: str | None = None,
    ) -> Transaction:
        """A buy or sell with its amount derived: quantity x price rounded to the cent."""
        amount = Money(round_money(price.amount * quantity), price.currency)
        return cls(
            transaction_id=transaction_id,
            type=type,
            trade_date=trade_date,
            symbol_id=symbol_id,
            quantity=quantity,
            price=price,
            amount=amount,
            fees=fees,
            source=source,
            external_reference=external_reference,
        )

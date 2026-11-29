"""Ledger aggregates: one `SymbolLedger` per Symbol and one `AccountLedger` (spec 04, GD 3)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from uuid import UUID

from app.portfolio.domain.errors import (
    InvalidTransactionError,
    NegativeHoldingError,
    UnknownTransactionError,
)
from app.portfolio.domain.holding import Holding
from app.portfolio.domain.transaction import EUR, Transaction, TransactionType
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId

_ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class _Position:
    """Running totals while replaying a ledger; plain Decimals, unrounded."""

    shares: Decimal = _ZERO
    cost_basis: Decimal = _ZERO
    realized_gain: Decimal = _ZERO
    dividends: Decimal = _ZERO
    fees_paid: Decimal = _ZERO

    @property
    def average_cost(self) -> Decimal:
        return self.cost_basis / self.shares if self.shares else _ZERO

    def apply(self, tx: Transaction) -> _Position:
        """Grill Decision 1: fees of every kind go to fees paid only, never to the cost.
        A sell beyond the shares held raises `NegativeHoldingError`."""
        fees_paid = self.fees_paid + tx.fees.amount
        match tx.type:
            case TransactionType.BUY:
                return self._buy(*_trade(tx), fees_paid)
            case TransactionType.SELL:
                quantity, price = _trade(tx)
                if quantity > self.shares:
                    raise NegativeHoldingError(tx.trade_date, self.shares, quantity)
                return self._sell(quantity, price, fees_paid)
            case TransactionType.DIVIDEND:
                return replace(self, dividends=self.dividends + tx.amount.amount)
            case TransactionType.FEE:
                return replace(self, fees_paid=fees_paid + tx.amount.amount)

    def apply_floored(self, tx: Transaction) -> _Position:
        """What-if replay step (not the aggregate's): a sell beyond the shares held sells what
        is held instead of raising."""
        if tx.type is TransactionType.SELL:
            quantity, price = _trade(tx)
            if quantity > self.shares:
                return self._sell(self.shares, price, self.fees_paid + tx.fees.amount)
        return self.apply(tx)

    def _buy(self, quantity: Decimal, price: Decimal, fees_paid: Decimal) -> _Position:
        return replace(
            self,
            shares=self.shares + quantity,
            cost_basis=self.cost_basis + quantity * price,
            fees_paid=fees_paid,
        )

    def _sell(self, quantity: Decimal, price: Decimal, fees_paid: Decimal) -> _Position:
        """Removes quantity x average cost from the basis; a sell to zero clears the basis, so
        the next buy starts a fresh average."""
        shares = self.shares - quantity
        removed = self.cost_basis if shares == 0 else quantity * self.average_cost
        return replace(
            self,
            shares=shares,
            cost_basis=self.cost_basis - removed,
            realized_gain=self.realized_gain + quantity * price - removed,
            fees_paid=fees_paid,
        )


def _trade(tx: Transaction) -> tuple[Decimal, Decimal]:
    """(quantity, price) of a buy or sell; `Transaction` guarantees both are set."""
    if tx.quantity is None or tx.price is None:
        raise InvalidTransactionError(f"A {tx.type} needs a quantity and a price.")
    return tx.quantity, tx.price.amount


_SAME_DATE_RANK = {
    TransactionType.BUY: 0,
    TransactionType.SELL: 1,
    TransactionType.DIVIDEND: 2,
    TransactionType.FEE: 2,
}


def replay_order(transactions: Sequence[Transaction]) -> list[Transaction]:
    """Grill Decision 7: by trade date; within a date buys, then sells, then dividends and
    fees, then recording order (the order of `transactions`; the sort is stable)."""
    return sorted(transactions, key=lambda tx: (tx.trade_date, _SAME_DATE_RANK[tx.type]))


class _Ledger(ABC):
    """Shared commands. Each builds the new sequence, checks it whole, then swaps it in, so a
    refused command changes nothing. `version` is the loaded version for the repository's
    optimistic check; the domain never changes it."""

    def __init__(self, transactions: Sequence[Transaction], version: int) -> None:
        if version < 0:
            raise InvalidValueError("A ledger version cannot be negative.")
        self._version = version
        self._transactions: list[Transaction] = []
        for tx in transactions:
            self._require_fits(tx)
            self._require_new_id(tx.transaction_id, self._transactions)
            self._transactions.append(tx)
        self._check(self._transactions)

    @property
    def version(self) -> int:
        return self._version

    @property
    def transactions(self) -> tuple[Transaction, ...]:
        """In recording order."""
        return tuple(self._transactions)

    def record(self, tx: Transaction) -> None:
        self.record_all([tx])

    def record_all(self, transactions: Sequence[Transaction]) -> None:
        """Record several Transactions as one change, checked as a whole: their order among
        themselves does not matter, only the replay order does (an import, spec 05)."""
        changed = list(self._transactions)
        for tx in transactions:
            self._require_fits(tx)
            self._require_new_id(tx.transaction_id, changed)
            changed.append(tx)
        self._commit(changed)

    def replace(self, transaction_id: UUID, tx: Transaction) -> None:
        """Grill Decision 8: an edit keeps the ID, the type and the Symbol."""
        index = self._index_of(transaction_id)
        if tx.transaction_id != transaction_id:
            raise InvalidTransactionError("An edit cannot change the transaction ID.")
        if tx.type is not self._transactions[index].type:
            raise InvalidTransactionError("An edit cannot change the transaction type.")
        self._require_fits(tx)
        changed = list(self._transactions)
        changed[index] = tx
        self._commit(changed)

    def remove(self, transaction_id: UUID) -> None:
        index = self._index_of(transaction_id)
        self._commit(self._transactions[:index] + self._transactions[index + 1 :])

    def _index_of(self, transaction_id: UUID) -> int:
        for index, tx in enumerate(self._transactions):
            if tx.transaction_id == transaction_id:
                return index
        raise UnknownTransactionError(transaction_id)

    @staticmethod
    def _require_new_id(transaction_id: UUID, existing: Sequence[Transaction]) -> None:
        if any(tx.transaction_id == transaction_id for tx in existing):
            raise InvalidTransactionError(f"Transaction {transaction_id} is already recorded.")

    def _commit(self, transactions: list[Transaction]) -> None:
        self._check(transactions)
        self._transactions = transactions

    @abstractmethod
    def _require_fits(self, tx: Transaction) -> None:
        """Raise `InvalidTransactionError` if `tx` does not belong in this ledger."""

    @abstractmethod
    def _check(self, transactions: Sequence[Transaction]) -> None:
        """Raise if the whole sequence breaks the ledger's invariant."""


class SymbolLedger(_Ledger):
    """One Symbol's transactions; shares never go below zero at any date."""

    def __init__(
        self, symbol_id: SymbolId, transactions: Sequence[Transaction] = (), version: int = 0
    ) -> None:
        self._symbol_id = symbol_id
        super().__init__(transactions, version)

    @property
    def symbol_id(self) -> SymbolId:
        return self._symbol_id

    def holding(self) -> Holding:
        return holding_of_rows(self._symbol_id, self._transactions)

    def _require_fits(self, tx: Transaction) -> None:
        if tx.symbol_id != self._symbol_id:
            raise InvalidTransactionError(
                f"This ledger holds Symbol {self._symbol_id} only, not {tx.symbol_id}."
            )

    def _check(self, transactions: Sequence[Transaction]) -> None:
        _replay(transactions)


def _replay(transactions: Sequence[Transaction]) -> _Position:
    """Raises `NegativeHoldingError` at the first sell that takes shares below zero."""
    position = _Position()
    for tx in replay_order(transactions):
        position = position.apply(tx)
    return position


def _holding(symbol_id: SymbolId, position: _Position) -> Holding:
    return Holding(
        symbol_id=symbol_id,
        shares=position.shares,
        average_cost=Money(position.average_cost, EUR),
        cost_basis=Money(position.cost_basis, EUR),
        realized_gain=Money(position.realized_gain, EUR),
        dividends=Money(position.dividends, EUR),
        fees_paid=Money(position.fees_paid, EUR),
    )


def holding_of_rows(symbol_id: SymbolId, transactions: Sequence[Transaction]) -> Holding:
    """The Holding after one Symbol's stored Transactions, replayed strictly: raises
    `NegativeHoldingError` when they sell more than is held (an unfiltered read of a ledger the
    aggregate would refuse)."""
    return _holding(symbol_id, _replay(transactions))


def what_if_holding(symbol_id: SymbolId, transactions: Sequence[Transaction]) -> Holding:
    """The Holding after an arbitrary subset of one Symbol's Transactions (a what-if read, not
    an aggregate): a sell the subset cannot cover sells what is held, so shares never go below
    zero and nothing raises. Only `shares` is meaningful; the money fields describe no real
    position."""
    position = _Position()
    for tx in replay_order(transactions):
        position = position.apply_floored(tx)
    return _holding(symbol_id, position)


class AccountLedger(_Ledger):
    """Fees without a Symbol; no holding invariant."""

    def __init__(self, transactions: Sequence[Transaction] = (), version: int = 0) -> None:
        super().__init__(transactions, version)

    def _require_fits(self, tx: Transaction) -> None:
        if tx.type is not TransactionType.FEE or tx.symbol_id is not None:
            raise InvalidTransactionError("The account ledger holds fees without a Symbol only.")

    def _check(self, transactions: Sequence[Transaction]) -> None:
        """No holding invariant: fees only."""

    def fees_paid(self) -> Money:
        return Money(sum((tx.amount.amount for tx in self._transactions), _ZERO), EUR)

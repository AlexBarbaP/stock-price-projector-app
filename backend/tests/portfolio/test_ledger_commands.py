"""`SymbolLedger` and `AccountLedger` commands: record, replace, remove (spec 04, GD 3, 7, 8)."""

from datetime import date
from decimal import Decimal

import pytest

from app.portfolio.domain.errors import (
    InvalidTransactionError,
    NegativeHoldingError,
    UnknownTransactionError,
)
from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.portfolio.domain.transaction import Transaction, TransactionSource, TransactionType
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL, buy, eur, fee, sell


def test_a_sell_beyond_the_shares_held_is_refused_with_date_held_and_requested() -> None:
    ledger = SymbolLedger(SYMBOL)
    ledger.record(buy(date(2025, 1, 6), "10", "100"))

    with pytest.raises(NegativeHoldingError) as raised:
        ledger.record(sell(date(2025, 2, 3), "10.5", "110"))

    assert raised.value.trade_date == date(2025, 2, 3)
    assert raised.value.held == Decimal("10")
    assert raised.value.requested == Decimal("10.5")
    assert ledger.holding().shares == Decimal("10")


def test_removing_a_buy_a_later_sell_needs_is_refused_and_changes_nothing() -> None:
    ledger = SymbolLedger(SYMBOL)
    first = buy(date(2025, 1, 6), "4", "100")
    ledger.record(first)
    ledger.record(buy(date(2025, 1, 7), "6", "100"))
    ledger.record(sell(date(2025, 3, 3), "8", "120"))

    with pytest.raises(NegativeHoldingError) as raised:
        ledger.remove(first.transaction_id)

    assert raised.value.trade_date == date(2025, 3, 3)
    assert raised.value.held == Decimal("6")
    assert raised.value.requested == Decimal("8")
    assert ledger.holding().shares == Decimal("2")


def test_replacing_a_buy_changes_the_holding_and_keeps_recording_position() -> None:
    ledger = SymbolLedger(SYMBOL)
    original = buy(date(2025, 1, 6), "4", "100")
    ledger.record(original)
    ledger.record(buy(date(2025, 1, 7), "6", "110"))

    edited = buy(date(2025, 1, 6), "4", "90", transaction_id=original.transaction_id)
    ledger.replace(original.transaction_id, edited)

    # Basis 4 x 90 + 6 x 110 = 360 + 660 = 1,020 over 10 shares: average 102.
    assert ledger.holding().cost_basis == eur("1020")
    assert ledger.holding().average_cost == eur("102")
    assert ledger.transactions[0] == edited


def test_an_edit_that_breaks_a_later_sell_is_refused_and_changes_nothing() -> None:
    ledger = SymbolLedger(SYMBOL)
    original = buy(date(2025, 1, 6), "10", "100")
    ledger.record(original)
    ledger.record(sell(date(2025, 3, 3), "8", "120"))

    with pytest.raises(NegativeHoldingError) as raised:
        ledger.replace(
            original.transaction_id,
            buy(date(2025, 1, 6), "7", "100", transaction_id=original.transaction_id),
        )

    assert (raised.value.trade_date, raised.value.held, raised.value.requested) == (
        date(2025, 3, 3),
        Decimal("7"),
        Decimal("8"),
    )
    assert ledger.transactions[0] == original


def test_moving_a_buy_after_the_sell_it_covers_is_refused() -> None:
    ledger = SymbolLedger(SYMBOL)
    original = buy(date(2025, 1, 6), "10", "100")
    ledger.record(original)
    ledger.record(sell(date(2025, 3, 3), "8", "120"))

    with pytest.raises(NegativeHoldingError):
        ledger.replace(
            original.transaction_id,
            buy(date(2025, 3, 4), "10", "100", transaction_id=original.transaction_id),
        )


def test_an_edit_cannot_change_the_type_or_the_transaction_id() -> None:
    ledger = SymbolLedger(SYMBOL)
    original = buy(date(2025, 1, 6), "10", "100")
    ledger.record(original)

    with pytest.raises(InvalidTransactionError, match="type"):
        ledger.replace(
            original.transaction_id,
            sell(date(2025, 1, 6), "1", "100", transaction_id=original.transaction_id),
        )
    with pytest.raises(InvalidTransactionError, match="ID"):
        ledger.replace(original.transaction_id, buy(date(2025, 1, 6), "1", "100"))


def test_unknown_transactions_cannot_be_replaced_or_removed() -> None:
    ledger = SymbolLedger(SYMBOL)
    stranger = buy(date(2025, 1, 6), "1", "100")

    with pytest.raises(UnknownTransactionError):
        ledger.replace(stranger.transaction_id, stranger)
    with pytest.raises(UnknownTransactionError):
        ledger.remove(stranger.transaction_id)


def test_a_transaction_id_is_recorded_once() -> None:
    ledger = SymbolLedger(SYMBOL)
    once = buy(date(2025, 1, 6), "1", "100")
    ledger.record(once)

    with pytest.raises(InvalidTransactionError, match="already"):
        ledger.record(once)


def test_a_symbol_ledger_takes_only_its_own_symbols_transactions() -> None:
    ledger = SymbolLedger(SYMBOL)

    with pytest.raises(InvalidTransactionError, match="Symbol"):
        ledger.record(buy(date(2025, 1, 6), "1", "100", symbol=OTHER_SYMBOL))
    with pytest.raises(InvalidTransactionError, match="Symbol"):
        ledger.record(fee(date(2025, 1, 6), "1"))


def test_the_account_ledger_takes_only_fees_without_a_symbol() -> None:
    account = AccountLedger()

    with pytest.raises(InvalidTransactionError):
        account.record(fee(date(2025, 1, 6), "1", symbol=SYMBOL))
    with pytest.raises(InvalidTransactionError):
        account.record(buy(date(2025, 1, 6), "1", "100"))


def test_account_ledger_commands() -> None:
    account = AccountLedger()
    monthly = fee(date(2025, 1, 31), "2.50")
    account.record(monthly)
    account.record(fee(date(2025, 2, 28), "2.50"))

    account.replace(monthly.transaction_id, _fee_with_id(monthly, "3.00"))
    assert account.fees_paid() == eur("5.50")

    account.remove(monthly.transaction_id)
    assert account.fees_paid() == eur("2.50")
    assert len(account.transactions) == 1
    with pytest.raises(UnknownTransactionError):
        account.remove(monthly.transaction_id)


def test_a_ledger_loads_its_transactions_and_version_and_checks_them() -> None:
    first = buy(date(2025, 1, 6), "2", "100")
    ledger = SymbolLedger(SYMBOL, [first], version=7)
    assert ledger.version == 7
    assert ledger.symbol_id == SYMBOL
    assert ledger.transactions == (first,)
    assert AccountLedger([], version=3).version == 3

    with pytest.raises(NegativeHoldingError):
        SymbolLedger(SYMBOL, [first, sell(date(2025, 1, 5), "1", "100")], version=1)


def _fee_with_id(original: Transaction, amount: str) -> Transaction:
    return Transaction(
        transaction_id=original.transaction_id,
        type=TransactionType.FEE,
        trade_date=original.trade_date,
        symbol_id=None,
        quantity=None,
        price=None,
        amount=eur(amount),
        fees=eur(0),
        source=TransactionSource.MANUAL,
        external_reference=None,
    )


def test_removing_a_transaction_drops_it_from_the_holding() -> None:
    ledger = SymbolLedger(SYMBOL)
    ledger.record(buy(date(2025, 1, 6), "4", "100"))
    late_sell = sell(date(2025, 3, 3), "3", "120")
    ledger.record(late_sell)

    ledger.remove(late_sell.transaction_id)

    assert ledger.holding().shares == Decimal("4")
    assert ledger.holding().realized_gain == eur("0")
    assert ledger.transactions == (ledger.transactions[0],)

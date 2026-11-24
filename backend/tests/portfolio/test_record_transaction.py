"""RecordTransaction against in-memory fakes (use-case seam)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.portfolio.application.api import TransactionRecorded
from app.portfolio.application.commands.record_transaction import (
    RecordTransaction,
    RecordTransactionCommand,
)
from app.portfolio.application.errors import ConcurrentChangeError, SymbolNotTrackedError
from app.portfolio.domain.errors import InvalidTransactionError, NegativeHoldingError
from app.portfolio.domain.transaction import TransactionSource, TransactionType
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.fakes import FakeCatalog, InMemoryLedgers, RecordingPublisher
from tests.support.symbol_lock import NoSymbolLock

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)
DAY = date(2026, 11, 20)


class Setup:
    def __init__(self) -> None:
        self.ledgers = InMemoryLedgers()
        self.publisher = RecordingPublisher()
        self.record = RecordTransaction(
            self.ledgers,
            FakeCatalog(SYMBOL),
            self.publisher,
            FixedClock(AT),
            SequentialIdGenerator(),
            NoSymbolLock(),
        )


@pytest.fixture
def setup() -> Setup:
    return Setup()


def _buy(quantity: str = "10", price: str = "100", fees: str = "2", on: date = DAY):
    return RecordTransactionCommand(
        type=TransactionType.BUY,
        trade_date=on,
        symbol_id=SYMBOL,
        quantity=Decimal(quantity),
        price=Decimal(price),
        fees=Decimal(fees),
    )


def _sell(quantity: str, on: date = DAY):
    return RecordTransactionCommand(
        type=TransactionType.SELL,
        trade_date=on,
        symbol_id=SYMBOL,
        quantity=Decimal(quantity),
        price=Decimal("110"),
        fees=Decimal("1"),
    )


async def test_a_buy_is_recorded_with_its_amount_derived_and_the_manual_source(setup: Setup):
    tx = await setup.record(_buy("10", "100.5", "2"))

    assert tx.transaction_id == UUID(int=1)
    assert tx.amount.amount == Decimal("1005.00")
    assert tx.fees.amount == Decimal("2.00")
    assert tx.source is TransactionSource.MANUAL
    assert setup.ledgers.transactions(SYMBOL) == [tx]


async def test_values_are_rounded_half_even_at_the_boundary(setup: Setup):
    tx = await setup.record(_buy("1.0000005", "10.12345", "0.125"))

    assert str(tx.quantity) == "1.000000"
    assert tx.price is not None and str(tx.price.amount) == "10.1234"
    assert str(tx.fees.amount) == "0.12"
    assert str(tx.amount.amount) == "10.12"


async def test_a_sell_within_the_holding_is_recorded(setup: Setup):
    await setup.record(_buy("10"))

    tx = await setup.record(_sell("4"))

    assert tx.type is TransactionType.SELL
    assert len(setup.ledgers.transactions(SYMBOL)) == 2


async def test_a_dividend_is_recorded_with_an_amount_only(setup: Setup):
    tx = await setup.record(
        RecordTransactionCommand(
            type=TransactionType.DIVIDEND,
            trade_date=DAY,
            symbol_id=SYMBOL,
            amount=Decimal("12.345"),
        )
    )

    assert tx.quantity is None and tx.price is None
    assert str(tx.amount.amount) == "12.34"


async def test_a_fee_with_a_symbol_goes_to_that_symbols_ledger(setup: Setup):
    tx = await setup.record(
        RecordTransactionCommand(
            type=TransactionType.FEE, trade_date=DAY, symbol_id=SYMBOL, amount=Decimal("1.50")
        )
    )

    assert setup.ledgers.transactions(SYMBOL) == [tx]
    assert setup.ledgers.transactions(None) == []


async def test_a_fee_without_a_symbol_goes_to_the_account_ledger(setup: Setup):
    tx = await setup.record(
        RecordTransactionCommand(
            type=TransactionType.FEE, trade_date=DAY, symbol_id=None, amount=Decimal("1.50")
        )
    )

    assert setup.ledgers.transactions(None) == [tx]


async def test_an_untracked_symbol_is_refused_and_nothing_is_saved_or_published(setup: Setup):
    command = RecordTransactionCommand(
        type=TransactionType.BUY,
        trade_date=DAY,
        symbol_id=OTHER_SYMBOL,
        quantity=Decimal(1),
        price=Decimal(1),
    )

    with pytest.raises(SymbolNotTrackedError):
        await setup.record(command)

    assert setup.ledgers.saves == 0
    assert setup.publisher.events == []


async def test_an_oversell_raises_negative_holding_and_changes_nothing(setup: Setup):
    await setup.record(_buy("10"))

    with pytest.raises(NegativeHoldingError) as refused:
        await setup.record(_sell("10.5"))

    assert (refused.value.held, refused.value.requested) == (Decimal(10), Decimal("10.5"))
    assert len(setup.ledgers.transactions(SYMBOL)) == 1
    assert len(setup.publisher.events) == 1


async def test_a_buy_without_a_price_is_invalid(setup: Setup):
    command = RecordTransactionCommand(
        type=TransactionType.BUY, trade_date=DAY, symbol_id=SYMBOL, quantity=Decimal(1)
    )

    with pytest.raises(InvalidTransactionError):
        await setup.record(command)


async def test_an_amount_that_rounds_to_zero_is_invalid(setup: Setup):
    command = RecordTransactionCommand(
        type=TransactionType.DIVIDEND, trade_date=DAY, symbol_id=SYMBOL, amount=Decimal("0.001")
    )

    with pytest.raises(InvalidTransactionError):
        await setup.record(command)


async def test_the_event_carries_the_full_snapshot(setup: Setup):
    tx = await setup.record(_buy("10", "100.5", "2"))

    (event,) = setup.publisher.events
    assert isinstance(event, TransactionRecorded)
    assert event.event_id == UUID(int=2)
    assert event.occurred_at == AT
    snapshot = event.transaction
    assert snapshot.transaction_id == tx.transaction_id
    assert snapshot.type is TransactionType.BUY
    assert snapshot.symbol_id == SYMBOL.value
    assert snapshot.trade_date == DAY
    assert snapshot.quantity == Decimal("10")
    assert snapshot.price == Decimal("100.5")
    assert snapshot.amount == Decimal("1005.00")
    assert snapshot.fees == Decimal("2")
    assert snapshot.source is TransactionSource.MANUAL


async def test_a_lost_race_surfaces_as_a_concurrent_change(setup: Setup):
    first = await setup.ledgers.get(SYMBOL)
    await setup.record(_buy())

    with pytest.raises(ConcurrentChangeError):
        await setup.ledgers.save(first)

"""EditTransaction and DeleteTransaction against in-memory fakes (use-case seam)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.portfolio.application.api import TransactionDeleted, TransactionEdited
from app.portfolio.application.commands.delete_transaction import DeleteTransaction
from app.portfolio.application.commands.edit_transaction import (
    EditTransaction,
    EditTransactionCommand,
)
from app.portfolio.application.commands.record_transaction import (
    RecordTransaction,
    RecordTransactionCommand,
)
from app.portfolio.application.errors import ConcurrentChangeError
from app.portfolio.domain.errors import (
    InvalidTransactionError,
    NegativeHoldingError,
    UnknownTransactionError,
)
from app.portfolio.domain.ledger import SymbolLedger
from app.portfolio.domain.transaction import TransactionType
from app.shared_kernel import SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.fakes import FakeCatalog, InMemoryLedgers, RecordingPublisher
from tests.support.symbol_lock import NoSymbolLock

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)
JAN = date(2026, 1, 10)
FEB = date(2026, 2, 10)
MAR = date(2026, 3, 10)


class Setup:
    def __init__(self) -> None:
        self.ledgers = InMemoryLedgers()
        self.publisher = RecordingPublisher()
        ids = SequentialIdGenerator()
        clock = FixedClock(AT)
        self.record = RecordTransaction(
            self.ledgers, FakeCatalog(SYMBOL), self.publisher, clock, ids, NoSymbolLock()
        )
        self.edit = EditTransaction(self.ledgers, self.publisher, clock, ids, NoSymbolLock())
        self.delete = DeleteTransaction(self.ledgers, self.publisher, clock, ids)

    async def buy(self, quantity: str, on: date) -> UUID:
        tx = await self.record(
            RecordTransactionCommand(
                type=TransactionType.BUY,
                trade_date=on,
                symbol_id=SYMBOL,
                quantity=Decimal(quantity),
                price=Decimal("100"),
                fees=Decimal("2"),
            )
        )
        return tx.transaction_id

    async def sell(self, quantity: str, on: date) -> UUID:
        tx = await self.record(
            RecordTransactionCommand(
                type=TransactionType.SELL,
                trade_date=on,
                symbol_id=SYMBOL,
                quantity=Decimal(quantity),
                price=Decimal("110"),
            )
        )
        return tx.transaction_id


@pytest.fixture
def setup() -> Setup:
    return Setup()


def _edit_buy(
    transaction_id: UUID, quantity: str, on: date, price: str = "100", symbol: SymbolId = SYMBOL
) -> EditTransactionCommand:
    return EditTransactionCommand(
        transaction_id=transaction_id,
        values=RecordTransactionCommand(
            type=TransactionType.BUY,
            trade_date=on,
            symbol_id=symbol,
            quantity=Decimal(quantity),
            price=Decimal(price),
            fees=Decimal("2"),
        ),
    )


def _edit_sell(transaction_id: UUID, quantity: str, on: date) -> EditTransactionCommand:
    return EditTransactionCommand(
        transaction_id=transaction_id,
        values=RecordTransactionCommand(
            type=TransactionType.SELL,
            trade_date=on,
            symbol_id=SYMBOL,
            quantity=Decimal(quantity),
            price=Decimal("110"),
        ),
    )


async def test_a_valid_edit_updates_the_transaction_and_the_holding(setup: Setup):
    buy_id = await setup.buy("10", JAN)

    edited = await setup.edit(_edit_buy(buy_id, "12.5", FEB, price="90.12345"))

    assert edited.transaction_id == buy_id
    assert edited.trade_date == FEB
    assert str(edited.quantity) == "12.500000"
    assert edited.price is not None and str(edited.price.amount) == "90.1234"
    assert str(edited.amount.amount) == "1126.54"
    (stored,) = setup.ledgers.transactions(SYMBOL)
    assert stored == edited
    ledger = await setup.ledgers.get(SYMBOL)
    assert isinstance(ledger, SymbolLedger)
    assert ledger.holding().shares == Decimal("12.5")


async def test_an_edit_that_changes_nothing_saves_and_publishes_nothing(setup: Setup):
    buy_id = await setup.buy("10", JAN)
    saves, events = setup.ledgers.saves, len(setup.publisher.events)

    unchanged = await setup.edit(_edit_buy(buy_id, "10", JAN))

    assert unchanged.transaction_id == buy_id
    assert setup.ledgers.saves == saves
    assert len(setup.publisher.events) == events
    ledger = await setup.ledgers.get(SYMBOL)
    assert ledger.version == 1


async def test_an_edit_whose_values_round_to_the_stored_ones_is_a_no_op(setup: Setup):
    buy_id = await setup.buy("10", JAN)
    events = len(setup.publisher.events)

    await setup.edit(_edit_buy(buy_id, "10.0000004", JAN, price="100.00004"))

    assert len(setup.publisher.events) == events


async def test_an_edit_lowering_a_buy_below_a_later_sell_is_refused_naming_the_date(setup: Setup):
    buy_id = await setup.buy("10", JAN)
    await setup.sell("8", FEB)

    with pytest.raises(NegativeHoldingError) as refused:
        await setup.edit(_edit_buy(buy_id, "5", JAN))

    assert refused.value.trade_date == FEB
    assert "2026-02-10" in str(refused.value)
    assert setup.ledgers.transactions(SYMBOL)[0].quantity == Decimal("10")
    assert len(setup.publisher.events) == 2


async def test_moving_a_sell_before_its_buy_is_refused(setup: Setup):
    await setup.buy("10", FEB)
    sell_id = await setup.sell("4", MAR)

    with pytest.raises(NegativeHoldingError) as refused:
        await setup.edit(_edit_sell(sell_id, "4", JAN))

    assert refused.value.trade_date == JAN


async def test_deleting_a_buy_a_later_sell_needs_is_refused(setup: Setup):
    buy_id = await setup.buy("10", JAN)
    await setup.sell("8", FEB)

    with pytest.raises(NegativeHoldingError):
        await setup.delete(buy_id)

    assert len(setup.ledgers.transactions(SYMBOL)) == 2
    assert len(setup.publisher.events) == 2


async def test_a_valid_delete_removes_the_transaction_and_updates_the_holding(setup: Setup):
    await setup.buy("10", JAN)
    sell_id = await setup.sell("8", FEB)

    await setup.delete(sell_id)

    assert len(setup.ledgers.transactions(SYMBOL)) == 1
    ledger = await setup.ledgers.get(SYMBOL)
    assert isinstance(ledger, SymbolLedger)
    assert ledger.holding().shares == Decimal(10)


async def test_changing_the_type_is_refused_with_advice_to_delete_and_add(setup: Setup):
    buy_id = await setup.buy("10", JAN)
    command = EditTransactionCommand(
        transaction_id=buy_id,
        values=RecordTransactionCommand(
            type=TransactionType.SELL,
            trade_date=JAN,
            symbol_id=SYMBOL,
            quantity=Decimal(1),
            price=Decimal(1),
        ),
    )

    with pytest.raises(InvalidTransactionError, match="delete"):
        await setup.edit(command)

    assert setup.ledgers.saves == 1


async def test_changing_the_symbol_is_refused_with_advice_to_delete_and_add(setup: Setup):
    buy_id = await setup.buy("10", JAN)

    with pytest.raises(InvalidTransactionError, match="delete"):
        await setup.edit(_edit_buy(buy_id, "10", JAN, symbol=OTHER_SYMBOL))

    assert setup.ledgers.saves == 1


async def test_an_unknown_id_is_refused_for_edit_and_delete(setup: Setup):
    await setup.buy("10", JAN)
    unknown = UUID(int=999)

    with pytest.raises(UnknownTransactionError):
        await setup.edit(_edit_buy(unknown, "1", JAN))
    with pytest.raises(UnknownTransactionError):
        await setup.delete(unknown)

    assert setup.ledgers.saves == 1


class _VanishingLedgers(InMemoryLedgers):
    """The lookup finds a ledger, but the transaction is gone by the time it is loaded."""

    async def find_by_transaction(self, transaction_id: UUID) -> SymbolLedger:
        return SymbolLedger(SYMBOL, [], 0)


async def test_a_transaction_vanishing_between_lookup_and_load_is_unknown():
    ledgers = _VanishingLedgers()
    publisher = RecordingPublisher()
    ids = SequentialIdGenerator()
    clock = FixedClock(AT)
    unknown = UUID(int=7)

    with pytest.raises(UnknownTransactionError):
        await EditTransaction(ledgers, publisher, clock, ids, NoSymbolLock())(
            _edit_buy(unknown, "1", JAN)
        )
    with pytest.raises(UnknownTransactionError):
        await DeleteTransaction(ledgers, publisher, clock, ids)(unknown)

    assert ledgers.saves == 0


async def test_edit_keeps_the_source_and_reference_of_the_transaction(setup: Setup):
    buy_id = await setup.buy("10", JAN)
    before = setup.ledgers.transactions(SYMBOL)[0]

    edited = await setup.edit(_edit_buy(buy_id, "11", JAN))

    assert (edited.source, edited.external_reference) == (before.source, before.external_reference)


async def test_edit_publishes_before_and_after_snapshots(setup: Setup):
    buy_id = await setup.buy("10", JAN)

    await setup.edit(_edit_buy(buy_id, "12", FEB))

    event = setup.publisher.events[-1]
    assert isinstance(event, TransactionEdited)
    assert event.occurred_at == AT
    assert event.before.transaction_id == event.after.transaction_id == buy_id
    assert (event.before.quantity, event.before.trade_date) == (Decimal(10), JAN)
    assert (event.after.quantity, event.after.trade_date) == (Decimal(12), FEB)


async def test_a_delete_publishes_the_removed_snapshot(setup: Setup):
    await setup.buy("10", JAN)
    sell_id = await setup.sell("3", FEB)

    await setup.delete(sell_id)

    event = setup.publisher.events[-1]
    assert isinstance(event, TransactionDeleted)
    assert event.transaction.transaction_id == sell_id
    assert event.transaction.type is TransactionType.SELL
    assert event.transaction.quantity == Decimal(3)
    assert event.transaction.amount == Decimal("330.00")


async def test_a_lost_race_on_edit_or_delete_is_a_concurrent_change(setup: Setup):
    buy_id = await setup.buy("10", JAN)
    stale = await setup.ledgers.get(SYMBOL)
    await setup.edit(_edit_buy(buy_id, "11", JAN))

    with pytest.raises(ConcurrentChangeError):
        await setup.ledgers.save(stale)

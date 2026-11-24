"""PreviewTransaction against in-memory fakes (use-case seam)."""

from datetime import date
from decimal import Decimal

import pytest

from app.platform.ids import SequentialIdGenerator
from app.portfolio.application.commands.preview_transaction import PreviewTransaction
from app.portfolio.application.commands.record_transaction import RecordTransactionCommand
from app.portfolio.application.errors import SymbolNotTrackedError
from app.portfolio.domain.errors import InvalidTransactionError, NegativeHoldingError
from app.portfolio.domain.transaction import TransactionType
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL
from tests.portfolio.fakes import FakeCatalog, InMemoryLedgers

DAY = date(2026, 11, 20)


def _trade(type_: TransactionType, quantity: str, price: str = "100") -> RecordTransactionCommand:
    return RecordTransactionCommand(
        type=type_,
        trade_date=DAY,
        symbol_id=SYMBOL,
        quantity=Decimal(quantity),
        price=Decimal(price),
    )


@pytest.fixture
def ledgers() -> InMemoryLedgers:
    return InMemoryLedgers()


@pytest.fixture
def preview(ledgers: InMemoryLedgers) -> PreviewTransaction:
    return PreviewTransaction(ledgers, FakeCatalog(SYMBOL), SequentialIdGenerator())


async def test_the_amount_is_quantity_times_price_rounded_half_even(preview: PreviewTransaction):
    tx = await preview(_trade(TransactionType.BUY, "1.5", "10.005"))

    assert str(tx.amount.amount) == "15.01"


async def test_nothing_is_saved(preview: PreviewTransaction, ledgers: InMemoryLedgers):
    await preview(_trade(TransactionType.BUY, "2"))

    assert ledgers.saves == 0
    assert ledgers.transactions(SYMBOL) == []


async def test_an_oversell_is_refused_like_a_record(preview: PreviewTransaction):
    with pytest.raises(NegativeHoldingError):
        await preview(_trade(TransactionType.SELL, "1"))


async def test_an_untracked_symbol_is_refused(ledgers: InMemoryLedgers):
    preview = PreviewTransaction(ledgers, FakeCatalog(OTHER_SYMBOL), SequentialIdGenerator())

    with pytest.raises(SymbolNotTrackedError):
        await preview(_trade(TransactionType.BUY, "1"))


async def test_invalid_values_are_refused(preview: PreviewTransaction):
    with pytest.raises(InvalidTransactionError):
        await preview(
            RecordTransactionCommand(type=TransactionType.BUY, trade_date=DAY, symbol_id=SYMBOL)
        )

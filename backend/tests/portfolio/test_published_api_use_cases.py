"""`record_sell` and `ListCashFlows` at the use-case seam (in-memory fakes, hand-typed numbers)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.portfolio.application.api import (
    CashFlow,
    RecordSell,
    TransactionRecorded,
    TransactionRecordedResult,
)
from app.portfolio.application.commands.record_sell import record_sell
from app.portfolio.application.commands.record_transaction import RecordTransaction
from app.portfolio.application.queries.cash_flows import ListCashFlows
from app.portfolio.application.queries.views import TransactionFilters, TransactionRow
from app.portfolio.domain.errors import NegativeHoldingError
from app.portfolio.domain.transaction import Transaction, TransactionSource, TransactionType
from app.shared_kernel import DateRange, SymbolId
from tests.portfolio.builders import SYMBOL, buy, dividend, eur, fee, sell
from tests.portfolio.fakes import FakeCatalog, InMemoryLedgers, RecordingPublisher
from tests.support.symbol_lock import NoSymbolLock

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)


def _row(tx: Transaction) -> TransactionRow:
    return TransactionRow(
        id=tx.transaction_id,
        type=tx.type,
        trade_date=tx.trade_date,
        symbol_id=tx.symbol_id,
        symbol_name=None,
        ticker=None,
        quantity=tx.quantity,
        price=None if tx.price is None else tx.price.amount,
        amount=tx.amount.amount,
        fees=tx.fees.amount,
        source=tx.source,
        external_reference=None,
    )


class CashFlowReader:
    """Fake `TransactionReadModel`: filters inclusively by period like the real one."""

    def __init__(self, *transactions: Transaction) -> None:
        self._rows = [_row(tx) for tx in transactions]
        self.periods: list[DateRange | None] = []

    async def cash_flows(self, period: DateRange | None) -> list[TransactionRow]:
        self.periods.append(period)
        rows = [r for r in self._rows if period is None or period.contains(r.trade_date)]
        return sorted(rows, key=lambda r: r.trade_date)

    async def list(
        self, filters: TransactionFilters, after: tuple[date, UUID] | None, limit: int
    ) -> list[TransactionRow]:
        raise NotImplementedError

    async def all_ledger_rows(self) -> list[TransactionRow]:
        raise NotImplementedError

    async def ledger_rows(self, symbol_id: SymbolId) -> list[TransactionRow]:
        raise NotImplementedError


# Grill Decision 2: buy 10 @ 100 (fee 2), buy 10 @ 120 (fee 2), sell 5 @ 130 (fee 1).
JAN = date(2026, 1, 5)
FEB = date(2026, 2, 5)
MAR = date(2026, 3, 5)


def _decision_2() -> list[Transaction]:
    return [
        buy(JAN, "10", "100", "2"),
        buy(FEB, "10", "120", "2"),
        sell(MAR, "5", "130", "1"),
    ]


async def test_cash_flows_of_the_worked_example_are_signed_by_hand_typed_numbers():
    flows = await ListCashFlows(CashFlowReader(*_decision_2()))(None)

    assert [f.net_amount for f in flows] == [
        Decimal("-1002.00"),
        Decimal("-1202.00"),
        Decimal("649.00"),
    ]
    assert [f.gross_amount for f in flows] == [
        Decimal("1000.00"),
        Decimal("1200.00"),
        Decimal("650.00"),
    ]
    assert [f.fees for f in flows] == [Decimal("2.00"), Decimal("2.00"), Decimal("1.00")]
    net_invested = -sum((f.net_amount for f in flows if f.type is TransactionType.BUY), Decimal(0))
    withdrawn = sum((f.net_amount for f in flows if f.type is TransactionType.SELL), Decimal(0))
    assert net_invested - withdrawn == Decimal("1555.00")
    assert withdrawn == Decimal("649.00")


async def test_a_cash_flow_carries_the_transaction_fields():
    tx = buy(JAN, "10", "100", "2")
    [flow] = await ListCashFlows(CashFlowReader(tx))(None)

    assert flow == CashFlow(
        transaction_id=tx.transaction_id,
        trade_date=JAN,
        type=TransactionType.BUY,
        symbol_id=SYMBOL,
        quantity=Decimal("10"),
        price=Decimal("100"),
        gross_amount=Decimal("1000.00"),
        fees=Decimal("2.00"),
        net_amount=Decimal("-1002.00"),
    )


async def test_dividends_add_and_standalone_fees_subtract():
    flows = await ListCashFlows(CashFlowReader(dividend(JAN, "12.50"), fee(FEB, "3.00")))(None)

    assert [(f.type, f.gross_amount, f.net_amount) for f in flows] == [
        (TransactionType.DIVIDEND, Decimal("12.50"), Decimal("12.50")),
        (TransactionType.FEE, Decimal("3.00"), Decimal("-3.00")),
    ]
    assert flows[0].quantity is None
    assert flows[1].symbol_id is None


async def test_the_period_is_passed_on_and_the_result_sorted_by_date():
    reader = CashFlowReader(sell(MAR, "5", "130", "1"), buy(JAN, "10", "100", "2"), *_decision_2())
    period = DateRange(JAN, MAR)

    flows = await ListCashFlows(reader)(period)

    assert reader.periods == [period]
    assert [f.trade_date for f in flows] == [JAN, JAN, FEB, MAR, MAR]
    narrow = await ListCashFlows(reader)(DateRange(FEB, FEB))
    assert [f.trade_date for f in narrow] == [FEB]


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

    async def hold_ten(self) -> None:
        ledger = await self.ledgers.get(SYMBOL)
        ledger.record(buy(JAN, "10", "100", "2"))
        await self.ledgers.save(ledger)


@pytest.fixture
def setup() -> Setup:
    return Setup()


async def test_record_sell_records_a_manual_sell_and_publishes_the_event(setup: Setup):
    await setup.hold_ten()

    result = await record_sell(
        setup.record,
        RecordSell(
            symbol_id=SYMBOL,
            trade_date=MAR,
            quantity=Decimal("4"),
            price=Decimal("130"),
            fees=Decimal("1"),
        ),
    )

    assert isinstance(result, TransactionRecordedResult)
    [_, stored_sell] = setup.ledgers.transactions(SYMBOL)
    assert stored_sell.transaction_id == result.transaction_id
    assert stored_sell.type is TransactionType.SELL
    assert stored_sell.source is TransactionSource.MANUAL
    assert stored_sell.amount == eur("520.00")
    [event] = setup.publisher.events
    assert isinstance(event, TransactionRecorded)
    assert event.transaction.transaction_id == result.transaction_id


async def test_an_oversell_raises_and_records_nothing(setup: Setup):
    await setup.hold_ten()

    with pytest.raises(NegativeHoldingError):
        await record_sell(
            setup.record,
            RecordSell(
                symbol_id=SYMBOL,
                trade_date=MAR,
                quantity=Decimal("11"),
                price=Decimal("130"),
                fees=Decimal("0"),
            ),
        )

    assert len(setup.ledgers.transactions(SYMBOL)) == 1
    assert setup.publisher.events == []

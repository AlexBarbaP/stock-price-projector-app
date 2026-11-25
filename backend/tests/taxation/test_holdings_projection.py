"""Taxation's holding movements, fed by Portfolio's transaction events (real Postgres).

Seam (b): events go in through the subscriptions' handlers, shares held before a date come out
of the read port. Seam (d): the same against the real schema, with the N+1 detector on.
"""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.portfolio.application.api import (
    ImportedTransaction,
    TransactionDeleted,
    TransactionEdited,
    TransactionRecorded,
    TransactionsImported,
    TransactionSnapshot,
    TransactionType,
)
from app.portfolio.domain.transaction import TransactionSource
from app.ports.events import DomainEvent, HandlerContext
from app.taxation.adapters.inbound.events import subscriptions
from app.taxation.adapters.outbound.holding_movements import SqlSharesHeldReader
from tests.support.n_plus_one import query_budget

AT = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
JAN_1 = date(2026, 1, 1)
VWCE = UUID(int=1001)
AGGH = UUID(int=1002)


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE taxation.holding_movement"))
    yield eng
    await eng.dispose()


def _event_id(n: int) -> UUID:
    """Ordered like UUIDv7 event IDs: a higher n is a later event."""
    return UUID(int=(7 << 76) | n)


def _snapshot(
    tx: int,
    *,
    type: TransactionType = TransactionType.BUY,
    symbol: UUID | None = VWCE,
    day: date = date(2025, 6, 2),
    quantity: str | None = "10",
) -> TransactionSnapshot:
    return TransactionSnapshot(
        transaction_id=UUID(int=tx),
        type=type,
        symbol_id=symbol,
        trade_date=day,
        quantity=None if quantity is None else Decimal(quantity),
        price=Decimal("100"),
        amount=Decimal("1000"),
        fees=Decimal("1"),
        source=TransactionSource.MANUAL,
    )


def recorded(n: int, snap: TransactionSnapshot) -> TransactionRecorded:
    return TransactionRecorded(event_id=_event_id(n), occurred_at=AT, transaction=snap)


def edited(n: int, before: TransactionSnapshot, after: TransactionSnapshot) -> TransactionEdited:
    return TransactionEdited(event_id=_event_id(n), occurred_at=AT, before=before, after=after)


def deleted(n: int, snap: TransactionSnapshot) -> TransactionDeleted:
    return TransactionDeleted(event_id=_event_id(n), occurred_at=AT, transaction=snap)


async def feed(engine: AsyncEngine, *events: DomainEvent) -> None:
    """Deliver each event to Taxation's handlers in its own transaction, like the dispatcher."""
    factory = create_session_factory(engine)
    for event in events:
        for sub in subscriptions():
            if isinstance(event, sub.event_type):
                async with factory() as session, session.begin():
                    await sub.handle(event, HandlerContext(session, FixedClock(AT)))


async def held(engine: AsyncEngine, before: date = JAN_1) -> dict[UUID, Decimal]:
    async with create_session_factory(engine)() as session:
        result = await SqlSharesHeldReader(session).shares_before(before)
    return {s.value: q for s, q in result.items()}


async def test_a_buy_adds_and_a_sell_subtracts_shares(engine: AsyncEngine):
    await feed(
        engine,
        recorded(1, _snapshot(1, quantity="10")),
        recorded(2, _snapshot(2, type=TransactionType.SELL, quantity="4")),
        recorded(3, _snapshot(3, symbol=AGGH, quantity="2.5")),
    )

    assert await held(engine) == {VWCE: Decimal("6"), AGGH: Decimal("2.5")}


async def test_fees_and_dividends_store_nothing(engine: AsyncEngine):
    await feed(
        engine,
        recorded(1, _snapshot(1, type=TransactionType.DIVIDEND, quantity=None)),
        recorded(2, _snapshot(2, type=TransactionType.FEE, symbol=None, quantity=None)),
    )

    async with engine.connect() as conn:
        count = (
            await conn.execute(text("SELECT count(*) FROM taxation.holding_movement"))
        ).scalar()
    assert count == 0


async def test_only_trades_before_the_date_count(engine: AsyncEngine):
    await feed(
        engine,
        recorded(1, _snapshot(1, day=date(2025, 12, 31), quantity="3")),
        recorded(2, _snapshot(2, day=JAN_1, quantity="5")),
    )

    assert await held(engine) == {VWCE: Decimal("3")}
    assert await held(engine, date(2026, 1, 2)) == {VWCE: Decimal("8")}


async def test_a_fully_sold_symbol_is_not_listed(engine: AsyncEngine):
    await feed(
        engine,
        recorded(1, _snapshot(1, quantity="4")),
        recorded(2, _snapshot(2, type=TransactionType.SELL, quantity="4")),
    )

    assert await held(engine) == {}


async def test_the_same_event_twice_counts_once(engine: AsyncEngine):
    event = recorded(1, _snapshot(1, quantity="10"))

    await feed(engine, event, event)

    assert await held(engine) == {VWCE: Decimal("10")}


async def test_an_edit_replaces_the_movement(engine: AsyncEngine):
    before = _snapshot(1, quantity="10")
    after = _snapshot(1, quantity="7", day=date(2025, 7, 1))

    await feed(engine, recorded(1, before), edited(2, before, after))

    assert await held(engine) == {VWCE: Decimal("7")}


async def test_an_edit_moving_a_trade_past_the_date_removes_it_from_the_count(
    engine: AsyncEngine,
):
    before = _snapshot(1, quantity="10")
    after = _snapshot(1, quantity="10", day=date(2026, 3, 1))

    await feed(engine, recorded(1, before), edited(2, before, after))

    assert await held(engine) == {}


async def test_an_edit_that_is_no_longer_a_trade_removes_the_movement(engine: AsyncEngine):
    before = _snapshot(1, quantity="10")
    after = _snapshot(1, type=TransactionType.DIVIDEND, quantity=None)

    await feed(engine, recorded(1, before), edited(2, before, after))

    assert await held(engine) == {}


async def test_an_older_edit_arriving_late_changes_nothing(engine: AsyncEngine):
    first = _snapshot(1, quantity="10")
    second = _snapshot(1, quantity="7")
    third = _snapshot(1, quantity="5")

    await feed(engine, recorded(1, first), edited(3, second, third), edited(2, first, second))

    assert await held(engine) == {VWCE: Decimal("5")}


async def test_an_edit_arriving_before_its_recording_still_wins(engine: AsyncEngine):
    first = _snapshot(1, quantity="10")
    second = _snapshot(1, quantity="7")

    await feed(engine, edited(2, first, second), recorded(1, first))

    assert await held(engine) == {VWCE: Decimal("7")}


async def test_a_delete_removes_the_movement(engine: AsyncEngine):
    snap = _snapshot(1, quantity="10")

    await feed(engine, recorded(1, snap), deleted(2, snap))

    assert await held(engine) == {}


async def test_an_edit_after_a_delete_is_ignored(engine: AsyncEngine):
    snap = _snapshot(1, quantity="10")
    after = _snapshot(1, quantity="7")

    await feed(engine, recorded(1, snap), deleted(2, snap), edited(3, snap, after))

    assert await held(engine) == {}


async def test_a_delete_arriving_before_the_recording_wins(engine: AsyncEngine):
    snap = _snapshot(1, quantity="10")

    await feed(engine, deleted(2, snap), recorded(1, snap))

    assert await held(engine) == {}


async def test_an_import_inserts_every_movement(engine: AsyncEngine):
    imported = TransactionsImported(
        event_id=_event_id(1),
        occurred_at=AT,
        import_id=UUID(int=9),
        source=TransactionSource.DEGIRO_IMPORT,
        transactions=(
            ImportedTransaction(
                transaction_id=UUID(int=1),
                type=TransactionType.BUY,
                symbol_id=VWCE,
                trade_date=date(2025, 3, 1),
                quantity=Decimal("3"),
            ),
            ImportedTransaction(
                transaction_id=UUID(int=2),
                type=TransactionType.SELL,
                symbol_id=VWCE,
                trade_date=date(2025, 4, 1),
                quantity=Decimal("1"),
            ),
            ImportedTransaction(
                transaction_id=UUID(int=3),
                type=TransactionType.DIVIDEND,
                symbol_id=VWCE,
                trade_date=date(2025, 4, 1),
                quantity=None,
            ),
            ImportedTransaction(
                transaction_id=UUID(int=4),
                type=TransactionType.FEE,
                symbol_id=None,
                trade_date=date(2025, 4, 1),
                quantity=None,
            ),
        ),
    )

    await feed(engine, imported, imported)

    assert await held(engine) == {VWCE: Decimal("2")}


async def test_an_edit_of_an_imported_transaction_wins_over_the_import(engine: AsyncEngine):
    imported = TransactionsImported(
        event_id=_event_id(1),
        occurred_at=AT,
        import_id=UUID(int=9),
        source=TransactionSource.DEGIRO_IMPORT,
        transactions=(
            ImportedTransaction(
                transaction_id=UUID(int=1),
                type=TransactionType.BUY,
                symbol_id=VWCE,
                trade_date=date(2025, 3, 1),
                quantity=Decimal("3"),
            ),
        ),
    )
    before = _snapshot(1, quantity="3", day=date(2025, 3, 1))

    await feed(
        engine, edited(2, before, _snapshot(1, quantity="4", day=date(2025, 3, 1))), imported
    )

    assert await held(engine) == {VWCE: Decimal("4")}


async def test_handlers_stay_within_the_query_budget(engine: AsyncEngine):
    many = tuple(
        ImportedTransaction(
            transaction_id=UUID(int=100 + i),
            type=TransactionType.BUY,
            symbol_id=VWCE,
            trade_date=date(2025, 3, 1),
            quantity=Decimal("1"),
        )
        for i in range(12)
    )
    imported = TransactionsImported(
        event_id=_event_id(1),
        occurred_at=AT,
        import_id=UUID(int=9),
        source=TransactionSource.DEGIRO_IMPORT,
        transactions=many,
    )

    with query_budget():
        await feed(engine, imported)
        assert await held(engine) == {VWCE: Decimal("12")}

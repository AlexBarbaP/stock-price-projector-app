"""Taxation's holding movements, fed by Portfolio's transaction events (real Postgres).

Seam (b): events go in through the subscriptions' handlers, shares held before a date come out
of the read port. Seam (d): the same against the real schema, with the N+1 detector on.
"""

from collections.abc import AsyncIterator
from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.database import create_session_factory
from app.portfolio.application.api import (
    ImportedTransaction,
    TransactionsImported,
    TransactionType,
)
from app.portfolio.domain.transaction import TransactionSource
from app.taxation.adapters.outbound.holding_movements import SqlSharesHeldReader
from app.taxation.application.commands.project_holdings import InvalidTransactionEventError
from tests.support.n_plus_one import query_budget
from tests.taxation.support import (
    AT,
    VWCE,
    deleted,
    edited,
    event_id,
    feed,
    recorded,
    snapshot,
)

JAN_1 = date(2026, 1, 1)
AGGH = UUID(int=1002)


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE taxation.holding_movement"))
    yield eng
    await eng.dispose()


async def held(engine: AsyncEngine, before: date = JAN_1) -> dict[UUID, Decimal]:
    async with create_session_factory(engine)() as session:
        result = await SqlSharesHeldReader(session).shares_before(before)
    return {s.value: q for s, q in result.items()}


async def test_a_buy_adds_and_a_sell_subtracts_shares(engine: AsyncEngine):
    await feed(
        engine,
        recorded(1, snapshot(1, quantity="10")),
        recorded(2, snapshot(2, type=TransactionType.SELL, quantity="4")),
        recorded(3, snapshot(3, symbol=AGGH, quantity="2.5")),
    )

    assert await held(engine) == {VWCE: Decimal("6"), AGGH: Decimal("2.5")}


async def _rows(engine: AsyncEngine) -> list[tuple[int, Decimal, bool]]:
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT transaction_id, shares_change, tombstone FROM taxation.holding_movement"
                " ORDER BY transaction_id"
            )
        )
        return [(int(row[0].int), row[1], row[2]) for row in result]


async def test_fees_and_dividends_leave_zero_share_markers(engine: AsyncEngine):
    await feed(
        engine,
        recorded(1, snapshot(1, type=TransactionType.DIVIDEND, quantity=None)),
        recorded(2, snapshot(2, type=TransactionType.FEE, symbol=None, quantity=None)),
    )

    assert await _rows(engine) == [(1, Decimal(0), False), (2, Decimal(0), False)]
    assert await held(engine) == {}


async def test_a_late_older_trade_cannot_insert_a_movement_over_a_non_trade_edit(
    engine: AsyncEngine,
):
    trade_snap = snapshot(1, quantity="10")
    dividend = snapshot(1, type=TransactionType.DIVIDEND, quantity=None)

    await feed(engine, edited(3, trade_snap, dividend), recorded(1, trade_snap))

    assert await held(engine) == {}


async def test_a_late_older_trade_cannot_insert_a_movement_after_a_non_trade_delete(
    engine: AsyncEngine,
):
    dividend = snapshot(1, type=TransactionType.DIVIDEND, quantity=None)

    await feed(engine, deleted(3, dividend), recorded(1, snapshot(1, quantity="10")))

    assert await held(engine) == {}
    assert await _rows(engine) == [(1, Decimal(0), True)]


async def test_a_buy_without_a_quantity_is_refused_so_the_delivery_dead_letters(
    engine: AsyncEngine,
):
    with pytest.raises(InvalidTransactionEventError):
        await feed(engine, recorded(1, snapshot(1, quantity=None)))

    with pytest.raises(InvalidTransactionEventError):
        await feed(engine, recorded(2, snapshot(2, type=TransactionType.SELL, symbol=None)))


async def test_the_first_year_skips_a_tombstoned_earliest_movement(engine: AsyncEngine):
    early = snapshot(1, day=date(2019, 5, 1))
    later = snapshot(2, day=date(2022, 5, 1))

    await feed(engine, recorded(1, early), recorded(2, later), deleted(3, early))

    async with create_session_factory(engine)() as session:
        assert await SqlSharesHeldReader(session).first_year() == 2022


async def test_only_trades_before_the_date_count(engine: AsyncEngine):
    await feed(
        engine,
        recorded(1, snapshot(1, day=date(2025, 12, 31), quantity="3")),
        recorded(2, snapshot(2, day=JAN_1, quantity="5")),
    )

    assert await held(engine) == {VWCE: Decimal("3")}
    assert await held(engine, date(2026, 1, 2)) == {VWCE: Decimal("8")}


async def test_a_fully_sold_symbol_is_not_listed(engine: AsyncEngine):
    await feed(
        engine,
        recorded(1, snapshot(1, quantity="4")),
        recorded(2, snapshot(2, type=TransactionType.SELL, quantity="4")),
    )

    assert await held(engine) == {}


async def test_the_same_event_twice_counts_once(engine: AsyncEngine):
    event = recorded(1, snapshot(1, quantity="10"))

    await feed(engine, event, event)

    assert await held(engine) == {VWCE: Decimal("10")}


async def test_an_edit_replaces_the_movement(engine: AsyncEngine):
    before = snapshot(1, quantity="10")
    after = snapshot(1, quantity="7", day=date(2025, 7, 1))

    await feed(engine, recorded(1, before), edited(2, before, after))

    assert await held(engine) == {VWCE: Decimal("7")}


async def test_an_edit_moving_a_trade_past_the_date_removes_it_from_the_count(
    engine: AsyncEngine,
):
    before = snapshot(1, quantity="10")
    after = snapshot(1, quantity="10", day=date(2026, 3, 1))

    await feed(engine, recorded(1, before), edited(2, before, after))

    assert await held(engine) == {}


async def test_an_edit_that_is_no_longer_a_trade_removes_the_movement(engine: AsyncEngine):
    before = snapshot(1, quantity="10")
    after = snapshot(1, type=TransactionType.DIVIDEND, quantity=None)

    await feed(engine, recorded(1, before), edited(2, before, after))

    assert await held(engine) == {}


async def test_an_older_edit_arriving_late_changes_nothing(engine: AsyncEngine):
    first = snapshot(1, quantity="10")
    second = snapshot(1, quantity="7")
    third = snapshot(1, quantity="5")

    await feed(engine, recorded(1, first), edited(3, second, third), edited(2, first, second))

    assert await held(engine) == {VWCE: Decimal("5")}


async def test_an_edit_arriving_before_its_recording_still_wins(engine: AsyncEngine):
    first = snapshot(1, quantity="10")
    second = snapshot(1, quantity="7")

    await feed(engine, edited(2, first, second), recorded(1, first))

    assert await held(engine) == {VWCE: Decimal("7")}


async def test_a_delete_removes_the_movement(engine: AsyncEngine):
    snap = snapshot(1, quantity="10")

    await feed(engine, recorded(1, snap), deleted(2, snap))

    assert await held(engine) == {}


async def test_an_edit_after_a_delete_is_ignored(engine: AsyncEngine):
    snap = snapshot(1, quantity="10")
    after = snapshot(1, quantity="7")

    await feed(engine, recorded(1, snap), deleted(2, snap), edited(3, snap, after))

    assert await held(engine) == {}


async def test_a_delete_arriving_before_the_recording_wins(engine: AsyncEngine):
    snap = snapshot(1, quantity="10")

    await feed(engine, deleted(2, snap), recorded(1, snap))

    assert await held(engine) == {}


async def test_an_import_inserts_every_movement(engine: AsyncEngine):
    imported = TransactionsImported(
        event_id=event_id(1),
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
        event_id=event_id(1),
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
    before = snapshot(1, quantity="3", day=date(2025, 3, 1))

    await feed(engine, edited(2, before, snapshot(1, quantity="4", day=date(2025, 3, 1))), imported)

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
        event_id=event_id(1),
        occurred_at=AT,
        import_id=UUID(int=9),
        source=TransactionSource.DEGIRO_IMPORT,
        transactions=many,
    )

    with query_budget():
        await feed(engine, imported)
        assert await held(engine) == {VWCE: Decimal("12")}

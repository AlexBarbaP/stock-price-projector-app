"""SqlLedgerRepository and the portfolio tables on real Postgres (adapter seam)."""

import asyncio
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.platform.clock import FixedClock
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.ids import SequentialIdGenerator
from app.platform.symbol_lock import SqlSymbolLock
from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.portfolio.application.api import DuplicateTransactionError
from app.portfolio.application.commands.record_transaction import (
    RecordTransaction,
    RecordTransactionCommand,
)
from app.portfolio.application.errors import ConcurrentChangeError
from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.portfolio.domain.transaction import (
    Transaction,
    TransactionSource,
    TransactionType,
)
from app.shared_kernel import SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL, buy, eur, fee, next_id, sell
from tests.portfolio.fakes import FakeCatalog
from tests.support.n_plus_one import query_budget

D1 = date(2026, 1, 5)
D2 = date(2026, 2, 5)
Sessions = async_sessionmaker[AsyncSession]

CLOCK = FixedClock(datetime(2026, 11, 24, 9, 30, tzinfo=UTC))


async def _save(sessions: Sessions, ledger: SymbolLedger | AccountLedger) -> None:
    async with sessions() as session, session.begin():
        await SqlLedgerRepository(session, CLOCK).save(ledger)


async def _load(
    sessions: Sessions, symbol_id: SymbolId | None = SYMBOL
) -> SymbolLedger | AccountLedger:
    async with sessions() as session, session.begin():
        return await SqlLedgerRepository(session, CLOCK).get(symbol_id)


async def test_a_ledger_never_saved_loads_empty_at_version_zero(sessions: Sessions):
    ledger = await _load(sessions)

    assert isinstance(ledger, SymbolLedger)
    assert (ledger.transactions, ledger.version) == ((), 0)


async def test_a_saved_ledger_round_trips_in_recording_order_with_its_version(sessions: Sessions):
    first, second = buy(D2, "10", "100.5", "2"), buy(D1, "2.5", "99", "0.5")
    ledger = SymbolLedger(SYMBOL)
    ledger.record(first)
    ledger.record(second)
    await _save(sessions, ledger)

    loaded = await _load(sessions)

    assert loaded.transactions == (first, second)
    assert loaded.version == 1


async def test_the_account_ledger_holds_fees_without_a_symbol(sessions: Sessions):
    account = AccountLedger()
    charge = fee(D1, "4.5")
    account.record(charge)
    await _save(sessions, account)

    loaded = await _load(sessions, None)

    assert isinstance(loaded, AccountLedger)
    assert loaded.transactions == (charge,)
    assert (await _load(sessions)).transactions == ()


async def test_saving_twice_adds_only_the_new_transactions_and_bumps_the_version(
    sessions: Sessions,
):
    ledger = SymbolLedger(SYMBOL)
    ledger.record(buy(D1, "10", "100"))
    await _save(sessions, ledger)
    loaded = await _load(sessions)
    loaded.record(sell(D2, "4", "110"))
    await _save(sessions, loaded)

    again = await _load(sessions)

    assert [tx.type for tx in again.transactions] == [TransactionType.BUY, TransactionType.SELL]
    assert again.version == 2


async def test_values_are_stored_exactly(sessions: Sessions, portfolio_engine: AsyncEngine):
    ledger = SymbolLedger(SYMBOL)
    ledger.record(buy(D1, "1.234567", "10.1234", "0.12"))
    await _save(sessions, ledger)

    async with portfolio_engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT quantity, price, amount, fees FROM portfolio.transaction")
            )
        ).one()

    assert [str(v) for v in row] == ["1.234567", "10.1234", "12.50", "0.12"]


async def test_a_stale_save_is_a_concurrent_change_and_the_winner_stays(sessions: Sessions):
    first, second = await _load(sessions), await _load(sessions)
    first.record(buy(D1, "1", "10"))
    second.record(buy(D1, "2", "10"))
    await _save(sessions, first)

    with pytest.raises(ConcurrentChangeError):
        await _save(sessions, second)

    stored = await _load(sessions)
    assert [tx.quantity for tx in stored.transactions] == [Decimal(1)]


async def test_a_stale_save_on_an_existing_ledger_is_also_refused(sessions: Sessions):
    seed = SymbolLedger(SYMBOL)
    seed.record(buy(D1, "10", "10"))
    await _save(sessions, seed)
    first, second = await _load(sessions), await _load(sessions)
    first.record(buy(D2, "1", "10"))
    second.record(buy(D2, "2", "10"))
    await _save(sessions, first)

    with pytest.raises(ConcurrentChangeError):
        await _save(sessions, second)


async def test_two_saves_racing_at_the_same_time_one_wins(sessions: Sessions):
    first, second = await _load(sessions), await _load(sessions)
    first.record(buy(D1, "1", "10"))
    second.record(buy(D1, "2", "10"))

    results = await asyncio.gather(
        _save(sessions, first), _save(sessions, second), return_exceptions=True
    )

    assert sorted(type(r).__name__ for r in results) == ["ConcurrentChangeError", "NoneType"]
    assert len((await _load(sessions)).transactions) == 1


def _imported(reference: str | None, source: TransactionSource) -> Transaction:
    return Transaction.trade(
        transaction_id=next_id(),
        type=TransactionType.BUY,
        trade_date=D1,
        symbol_id=SYMBOL,
        quantity=Decimal(1),
        price=eur("1"),
        fees=eur(0),
        source=source,
        external_reference=reference,
    )


async def test_a_second_row_with_the_same_source_and_reference_is_rejected(sessions: Sessions):
    ledger = SymbolLedger(SYMBOL)
    ledger.record(_imported("ref-1", TransactionSource.DEGIRO_IMPORT))
    await _save(sessions, ledger)
    other = await _load(sessions)
    other.record(buy(D2, "1", "1"))  # a manual row alongside is fine
    await _save(sessions, other)
    duplicate = await _load(sessions)
    duplicate.record(
        Transaction.trade(
            transaction_id=next_id(),
            type=TransactionType.BUY,
            trade_date=D2,
            symbol_id=SYMBOL,
            quantity=Decimal(1),
            price=eur("1"),
            fees=eur(0),
            source=TransactionSource.DEGIRO_IMPORT,
            external_reference="ref-1",
        )
    )

    with pytest.raises(DuplicateTransactionError):
        await _save(sessions, duplicate)


async def test_saving_the_same_ledger_twice_on_one_repository_inserts_nothing_again(
    sessions: Sessions,
):
    ledger = SymbolLedger(SYMBOL)
    ledger.record(buy(D1, "1", "1"))
    async with sessions() as session, session.begin():
        repository = SqlLedgerRepository(session, CLOCK)
        await repository.save(ledger)
        await repository.save(ledger)

    loaded = await _load(sessions)
    assert (len(loaded.transactions), loaded.version) == (1, 1)


async def test_a_second_transaction_saved_on_the_same_repository_lands_at_version_two(
    sessions: Sessions,
):
    ledger = SymbolLedger(SYMBOL)
    async with sessions() as session, session.begin():
        repository = SqlLedgerRepository(session, CLOCK)
        ledger.record(buy(D1, "1", "1"))
        await repository.save(ledger)
        ledger.record(buy(D2, "1", "1"))
        await repository.save(ledger)

    loaded = await _load(sessions)
    assert (len(loaded.transactions), loaded.version) == (2, 2)


async def test_the_same_reference_from_another_source_and_many_manual_rows_are_allowed(
    sessions: Sessions,
):
    ledger = SymbolLedger(SYMBOL)
    ledger.record(_imported("ref-1", TransactionSource.DEGIRO_IMPORT))
    for n in range(3):
        ledger.record(buy(D2, str(n + 1), "1"))
    ledger.record(
        Transaction.trade(
            transaction_id=next_id(),
            type=TransactionType.BUY,
            trade_date=D2,
            symbol_id=SYMBOL,
            quantity=Decimal(1),
            price=eur("1"),
            fees=eur(0),
            source=TransactionSource.IBKR_IMPORT,
            external_reference="ref-1",
        )
    )

    await _save(sessions, ledger)

    assert len((await _load(sessions)).transactions) == 5


async def test_loading_a_ledger_is_one_query_whatever_its_size(sessions: Sessions):
    ledger = SymbolLedger(SYMBOL)
    for n in range(40):
        ledger.record(buy(D1, "1", str(n + 1)))
    await _save(sessions, ledger)

    async with sessions() as session, session.begin():
        with query_budget() as counts:
            loaded = await SqlLedgerRepository(session, CLOCK).get(SYMBOL)

    assert len(loaded.transactions) == 40
    assert sum(counts.values()) == 1


def _record_use_case(session: AsyncSession) -> RecordTransaction:
    return RecordTransaction(
        SqlLedgerRepository(session, CLOCK),
        FakeCatalog(SYMBOL),
        OutboxEventPublisher(session, "portfolio"),
        FixedClock(datetime(2026, 11, 24, 9, 30, tzinfo=UTC)),
        SequentialIdGenerator(),
        SqlSymbolLock(session),
    )


_BUY = RecordTransactionCommand(
    type=TransactionType.BUY,
    trade_date=D1,
    symbol_id=SYMBOL,
    quantity=Decimal(3),
    price=Decimal(10),
)


async def _counts(engine: AsyncEngine) -> tuple[int, int]:
    async with engine.connect() as conn:
        tx = await conn.scalar(text("SELECT count(*) FROM portfolio.transaction"))
        events = await conn.scalar(text("SELECT count(*) FROM portfolio.outbox"))
    return int(tx or 0), int(events or 0)


async def test_the_transaction_and_its_event_commit_together(
    sessions: Sessions, portfolio_engine: AsyncEngine
):
    async with sessions() as session, session.begin():
        await _record_use_case(session)(_BUY)

    assert await _counts(portfolio_engine) == (1, 1)
    async with portfolio_engine.connect() as conn:
        event_type = await conn.scalar(text("SELECT event_type FROM portfolio.outbox"))
    assert event_type == "portfolio.TransactionRecorded"


async def test_a_rollback_leaves_neither_the_transaction_nor_the_event(
    sessions: Sessions, portfolio_engine: AsyncEngine
):
    async with sessions() as session:
        await session.begin()
        await _record_use_case(session)(_BUY)
        await session.rollback()

    assert await _counts(portfolio_engine) == (0, 0)


# Postgres takes at most 32,767 bind parameters per statement; a Transaction row has 11 columns,
# so one multi-row VALUES insert breaks above 2,978 rows.
ABOVE_THE_PARAMETER_LIMIT = 3_000


async def test_saving_more_rows_than_one_statement_can_bind_is_a_bounded_number_of_statements(
    sessions: Sessions,
):
    rows = [buy(D1, "1", "1", fees="0.5") for _ in range(ABOVE_THE_PARAMETER_LIMIT)]
    charges = [fee(D2, "1") for _ in range(ABOVE_THE_PARAMETER_LIMIT)]
    ledger, account = SymbolLedger(SYMBOL), AccountLedger()
    ledger.record_all(rows)
    account.record_all(charges)

    async with sessions() as session, session.begin():
        with query_budget() as counts:
            await SqlLedgerRepository(session, CLOCK).save_all([ledger, account])

    assert sum(counts.values()) <= 4
    assert (await _load(sessions)).transactions == tuple(rows)
    assert (await _load(sessions, None)).transactions == tuple(charges)


async def _load_both(sessions: Sessions) -> tuple[SymbolLedger, SymbolLedger]:
    async with sessions() as session, session.begin():
        found = await SqlLedgerRepository(session, CLOCK).get_many([SYMBOL, OTHER_SYMBOL])
    first, second = found[SYMBOL], found[OTHER_SYMBOL]
    assert isinstance(first, SymbolLedger) and isinstance(second, SymbolLedger)
    return first, second


async def _save_all(sessions: Sessions, *ledgers: SymbolLedger) -> None:
    async with sessions() as session, session.begin():
        await SqlLedgerRepository(session, CLOCK).save_all(ledgers)


async def test_one_stale_ledger_among_several_refuses_the_whole_save_all(
    sessions: Sessions, portfolio_engine: AsyncEngine
):
    seed_a, seed_b = SymbolLedger(SYMBOL), SymbolLedger(OTHER_SYMBOL)
    seed_a.record(buy(D1, "1", "10"))
    seed_b.record(buy(D1, "1", "10", symbol=OTHER_SYMBOL))
    await _save_all(sessions, seed_a, seed_b)
    mine_a, mine_b = await _load_both(sessions)
    rival_b = await _load(sessions, OTHER_SYMBOL)
    assert isinstance(rival_b, SymbolLedger)
    rival_b.record(buy(D2, "5", "10", symbol=OTHER_SYMBOL))
    await _save_all(sessions, rival_b)  # the rival commits first: B is now version 2
    mine_a.record(buy(D2, "2", "10"))
    mine_b.record(buy(D2, "3", "10", symbol=OTHER_SYMBOL))

    with pytest.raises(ConcurrentChangeError):
        await _save_all(sessions, mine_a, mine_b)

    async with portfolio_engine.connect() as conn:
        stored = (
            await conn.execute(text("SELECT symbol_id, quantity FROM portfolio.transaction"))
        ).all()
    quantities = sorted((str(r.symbol_id)[-1], str(r.quantity)) for r in stored)
    assert quantities == [("1", "1.000000"), ("2", "1.000000"), ("2", "5.000000")]


async def test_a_first_save_next_to_a_stale_ledger_writes_neither(
    sessions: Sessions, portfolio_engine: AsyncEngine
):
    seed_b = SymbolLedger(OTHER_SYMBOL)
    seed_b.record(buy(D1, "1", "10", symbol=OTHER_SYMBOL))
    await _save_all(sessions, seed_b)
    fresh_a, mine_b = SymbolLedger(SYMBOL), (await _load_both(sessions))[1]
    rival_b = await _load(sessions, OTHER_SYMBOL)
    assert isinstance(rival_b, SymbolLedger)
    rival_b.record(buy(D2, "5", "10", symbol=OTHER_SYMBOL))
    await _save_all(sessions, rival_b)
    fresh_a.record(buy(D2, "2", "10"))
    mine_b.record(buy(D2, "3", "10", symbol=OTHER_SYMBOL))

    with pytest.raises(ConcurrentChangeError):
        await _save_all(sessions, fresh_a, mine_b)

    async with portfolio_engine.connect() as conn:
        ledgers = (await conn.execute(text("SELECT count(*) FROM portfolio.ledger"))).scalar_one()
        txs = (await conn.execute(text("SELECT count(*) FROM portfolio.transaction"))).scalar_one()
    assert (ledgers, txs) == (1, 2)

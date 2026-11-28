"""Hypothesis properties of the Box 3 estimate (spec 07, seam c).

A generated valid history goes through Taxation's event handlers (ticket 01's `ProjectHoldings`)
as Portfolio would publish it: recordings, edits and deletes. The estimate query then reads the
projection. Its value on 1 January must equal spec 04's holdings (the `SymbolLedger` over the
same history, trades before 1 January) times the price used, summed over Symbols.
"""

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.portfolio.application.api import (
    TransactionDeleted,
    TransactionEdited,
    TransactionRecorded,
    TransactionSnapshot,
)
from app.portfolio.domain.ledger import SymbolLedger
from app.portfolio.domain.transaction import Transaction, TransactionType
from app.ports.events import DomainEvent
from app.shared_kernel import Money, SymbolId
from app.shared_kernel.rounding import round_money
from app.taxation.adapters.outbound.holding_movements import (
    SqlHoldingMovementRepository,
    SqlSharesHeldReader,
)
from app.taxation.application.commands.project_holdings import ProjectHoldings
from app.taxation.application.queries.box3_estimate import Box3EstimateView, EstimateBox3
from app.taxation.domain.box3_estimate import DatedClose
from app.taxation.domain.box3_rates import EUR, Box3Rates
from app.taxation.domain.holding_movement import HoldingMovement
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL, buy, sell
from tests.taxation.support import FakeClosePrices, FakeRates, FakeSymbolNames

YEAR = 2026
JAN_1 = date(YEAR, 1, 1)
START = date(2025, 10, 1)
SYMBOLS = (SYMBOL, OTHER_SYMBOL)
AT = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)

quantities = st.decimals(min_value=Decimal("0.000001"), max_value=Decimal(1000), places=6)
prices = st.decimals(min_value=Decimal("0.0001"), max_value=Decimal(10000), places=4)
fractions = st.decimals(min_value=Decimal(0), max_value=Decimal(1), places=4)


class InMemoryMovements:
    """The projection's write and read ports in memory, with the Postgres adapter's rules: a
    write yields to a later event and to a tombstone."""

    def __init__(self) -> None:
        self._rows: dict[UUID, tuple[HoldingMovement, bool]] = {}

    def _writable(self, transaction_id: UUID, event_id: UUID) -> bool:
        kept = self._rows.get(transaction_id)
        return kept is None or (kept[0].last_event_id < event_id and not kept[1])

    async def upsert(self, movements: Sequence[HoldingMovement]) -> None:
        for m in movements:
            if self._writable(m.transaction_id, m.last_event_id):
                self._rows[m.transaction_id] = (m, False)

    async def tombstone(self, movements: Sequence[HoldingMovement]) -> None:
        for m in movements:
            if self._writable(m.transaction_id, m.last_event_id):
                self._rows[m.transaction_id] = (replace(m, shares_change=Decimal(0)), True)

    async def first_year(self) -> int | None:
        years = [
            m.trade_date.year for m, tomb in self._rows.values() if not tomb and m.shares_change
        ]
        return min(years, default=None)

    async def shares_before(self, day: date) -> Mapping[SymbolId, Decimal]:
        held: dict[SymbolId, Decimal] = {}
        for m, _ in self._rows.values():
            if m.trade_date < day:
                held[m.symbol_id] = held.get(m.symbol_id, Decimal(0)) + m.shares_change
        return {s: q for s, q in held.items() if q != 0}


class PostgresMovements:
    """The same ports over the real adapters, one transaction per call like the dispatcher."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._factory = create_session_factory(engine)

    async def upsert(self, movements: Sequence[HoldingMovement]) -> None:
        async with self._factory() as session, session.begin():
            await SqlHoldingMovementRepository(session).upsert(movements)

    async def tombstone(self, movements: Sequence[HoldingMovement]) -> None:
        async with self._factory() as session, session.begin():
            await SqlHoldingMovementRepository(session).tombstone(movements)

    async def first_year(self) -> int | None:
        async with self._factory() as session:
            return await SqlSharesHeldReader(session).first_year()

    async def shares_before(self, day: date) -> Mapping[SymbolId, Decimal]:
        async with self._factory() as session:
            return await SqlSharesHeldReader(session).shares_before(day)


type Movements = InMemoryMovements | PostgresMovements


def _snapshot(tx: Transaction) -> TransactionSnapshot:
    assert tx.symbol_id is not None
    return TransactionSnapshot(
        transaction_id=tx.transaction_id,
        type=tx.type,
        symbol_id=tx.symbol_id.value,
        trade_date=tx.trade_date,
        quantity=tx.quantity,
        price=None if tx.price is None else tx.price.amount,
        amount=tx.amount.amount,
        fees=tx.fees.amount,
        source=tx.source,
    )


@dataclass(frozen=True)
class History:
    final: list[Transaction]
    """What Portfolio holds at the end; sells never exceed the shares held."""
    events: list[DomainEvent]
    """Portfolio's events, in publishing order, that lead to `final`."""


def _event_id(n: int) -> UUID:
    return UUID(int=(7 << 76) | n)


@st.composite
def histories(draw: st.DrawFn) -> History:
    day, held = START, {s: Decimal(0) for s in SYMBOLS}
    final: list[Transaction] = []
    for _ in range(draw(st.integers(min_value=0, max_value=12))):
        day += timedelta(days=draw(st.integers(min_value=0, max_value=20)))
        symbol = draw(st.sampled_from(SYMBOLS))
        price = str(draw(prices))
        if held[symbol] and draw(st.booleans()):
            quantity = draw(
                st.just(held[symbol])
                | st.decimals(min_value=Decimal("0.000001"), max_value=held[symbol], places=6)
            )
            held[symbol] -= quantity
            final.append(sell(day, str(quantity), price, symbol=symbol))
        else:
            quantity = draw(quantities)
            held[symbol] += quantity
            final.append(buy(day, str(quantity), price, symbol=symbol))

    events: list[DomainEvent] = []

    def next_id() -> UUID:
        return _event_id(len(events) + 1)

    for tx in final:
        if draw(st.booleans()):  # first recorded with other figures, then edited to the final
            trade = buy if tx.type is TransactionType.BUY else sell
            first = trade(
                draw(st.dates(START, JAN_1)),
                str(draw(quantities)),
                "1",
                symbol=tx.symbol_id or SYMBOL,  # an edit keeps the type and the Symbol
                transaction_id=tx.transaction_id,
            )
            events.append(
                TransactionRecorded(
                    event_id=next_id(), occurred_at=AT, transaction=_snapshot(first)
                )
            )
            events.append(
                TransactionEdited(
                    event_id=next_id(), occurred_at=AT, before=_snapshot(first), after=_snapshot(tx)
                )
            )
        else:
            events.append(
                TransactionRecorded(event_id=next_id(), occurred_at=AT, transaction=_snapshot(tx))
            )
    for _ in range(draw(st.integers(min_value=0, max_value=3))):  # recorded, then deleted
        gone = buy(
            draw(st.dates(START, JAN_1)),
            str(draw(quantities)),
            "1",
            symbol=draw(st.sampled_from(SYMBOLS)),
        )
        events.append(
            TransactionRecorded(event_id=next_id(), occurred_at=AT, transaction=_snapshot(gone))
        )
        events.append(
            TransactionDeleted(event_id=next_id(), occurred_at=AT, transaction=_snapshot(gone))
        )
    return History(final, events)


@st.composite
def closes(draw: st.DrawFn) -> dict[SymbolId, list[DatedClose]]:
    """Every Symbol has at least one close in the 7 days before 1 January or on it."""
    days = st.dates(JAN_1 - timedelta(days=7), JAN_1)
    return {
        s: sorted(
            {
                d: DatedClose(d, draw(prices)) for d in draw(st.sets(days, min_size=1, max_size=5))
            }.values(),
            key=lambda c: c.day,
        )
        for s in SYMBOLS
    }


@st.composite
def box3_rates(draw: st.DrawFn) -> Box3Rates:
    partner = draw(st.booleans())
    return Box3Rates.define(
        year=YEAR,
        deemed_return=draw(fractions),
        allowance_per_person=Money(
            draw(st.decimals(min_value=Decimal(0), max_value=Decimal(100000), places=2)), EUR
        ),
        rate=draw(fractions),
        fiscal_partner=partner,
        owners_allocation=draw(fractions) if partner else None,
        latest_year=YEAR + 1,
    )


async def _project(events: Sequence[DomainEvent], movements: Movements) -> None:
    handlers = ProjectHoldings(movements)
    for event in events:
        match event:
            case TransactionRecorded():
                await handlers.on_recorded(event)
            case TransactionEdited():
                await handlers.on_edited(event)
            case TransactionDeleted():
                await handlers.on_deleted(event)
            case _:
                raise AssertionError(f"unexpected event {event}")


async def _run(
    history: History,
    close_prices: Mapping[SymbolId, Sequence[DatedClose]],
    rates: Box3Rates,
    movements: Movements,
) -> Box3EstimateView:
    await _project(history.events, movements)
    query = EstimateBox3(
        movements,
        FakeRates(rates),
        FakeClosePrices(close_prices),
        FakeSymbolNames({}),
        FixedClock(AT),
    )
    return await query(YEAR)


def _estimate(
    history: History, close_prices: Mapping[SymbolId, Sequence[DatedClose]], rates: Box3Rates
) -> Box3EstimateView:
    return asyncio.run(_run(history, close_prices, rates, InMemoryMovements()))


async def _estimate_in_postgres(
    url: str,
    history: History,
    close_prices: Mapping[SymbolId, Sequence[DatedClose]],
    rates: Box3Rates,
) -> Box3EstimateView:
    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("TRUNCATE taxation.holding_movement"))
        return await _run(history, close_prices, rates, PostgresMovements(engine))
    finally:
        await engine.dispose()


def _last_close(series: Sequence[DatedClose]) -> Decimal:
    return max((c for c in series if c.day <= JAN_1), key=lambda c: c.day).close


def _assert_value_matches_portfolio(
    result: Box3EstimateView,
    history: History,
    close_prices: Mapping[SymbolId, Sequence[DatedClose]],
    rates: Box3Rates,
) -> None:
    before = [tx for tx in history.final if tx.trade_date < JAN_1]
    expected = sum(
        (
            SymbolLedger(s, [tx for tx in before if tx.symbol_id == s]).holding().shares
            * _last_close(close_prices[s])
            for s in SYMBOLS
        ),
        Decimal(0),
    )
    assert result.value_on_1_january == Money(round_money(expected), EUR)
    persons = 2 if rates.fiscal_partner else 1
    allowance = rates.allowance_per_person.amount * persons
    assert result.base == Money(round_money(max(Decimal(0), expected - allowance)), EUR)


@settings(deadline=None)
@given(histories(), closes(), box3_rates())
def test_the_value_on_1_january_is_portfolios_holdings_times_the_price_used(
    history: History, close_prices: dict[SymbolId, list[DatedClose]], rates: Box3Rates
):
    _assert_value_matches_portfolio(
        _estimate(history, close_prices, rates), history, close_prices, rates
    )


@settings(
    deadline=None,
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(histories(), closes(), box3_rates())
def test_the_same_holds_on_the_postgres_repository(
    migrated_url: str,
    history: History,
    close_prices: dict[SymbolId, list[DatedClose]],
    rates: Box3Rates,
):
    result = asyncio.run(_estimate_in_postgres(migrated_url, history, close_prices, rates))

    _assert_value_matches_portfolio(result, history, close_prices, rates)


@settings(deadline=None)
@given(histories(), closes(), box3_rates())
def test_the_tax_and_the_owners_share_are_never_negative_and_the_share_never_exceeds_the_tax(
    history: History, close_prices: dict[SymbolId, list[DatedClose]], rates: Box3Rates
):
    result = _estimate(history, close_prices, rates)

    assert result.household_tax is not None and result.owners_share is not None
    assert result.household_tax.amount >= 0
    assert result.owners_share.amount >= 0
    assert result.owners_share.amount <= result.household_tax.amount

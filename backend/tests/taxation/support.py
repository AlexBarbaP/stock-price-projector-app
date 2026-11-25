"""Shared test support of the taxation tests: fake ports and Portfolio event builders."""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine

from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.portfolio.application.api import (
    TransactionDeleted,
    TransactionEdited,
    TransactionRecorded,
    TransactionSnapshot,
    TransactionType,
)
from app.portfolio.domain.transaction import TransactionSource
from app.ports.events import DomainEvent, HandlerContext
from app.shared_kernel import DateRange, SymbolId
from app.taxation.adapters.inbound.events import subscriptions
from app.taxation.application.ports.outbound.symbol_names import SymbolLabel
from app.taxation.domain.box3_estimate import DatedClose
from app.taxation.domain.box3_rates import Box3Rates

AT = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
VWCE = UUID(int=1001)


class FakeRates:
    def __init__(self, *known: Box3Rates) -> None:
        self._known = {r.year: r for r in known}

    async def get(self, year: int) -> Box3Rates | None:
        return self._known.get(year)

    async def list_all(self) -> Sequence[Box3Rates]:
        return sorted(self._known.values(), key=lambda r: r.year)


class FakeClosePrices:
    """Answers from fixed closes, keeping only those inside the asked period, like Market Data."""

    def __init__(self, closes: Mapping[SymbolId, Sequence[DatedClose]]) -> None:
        self._closes = closes
        self.calls: list[tuple[list[SymbolId], DateRange]] = []

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, Sequence[DatedClose]]:
        self.calls.append((list(symbol_ids), period))
        return {
            s: [c for c in self._closes.get(s, []) if period.contains(c.day)] for s in symbol_ids
        }


class FakeSymbolNames:
    def __init__(self, known: Mapping[SymbolId, SymbolLabel]) -> None:
        self._known = known
        self.calls: list[list[SymbolId]] = []

    async def labels(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolLabel]:
        self.calls.append(list(symbol_ids))
        return {s: self._known[s] for s in symbol_ids if s in self._known}


def event_id(n: int) -> UUID:
    """Ordered like UUIDv7 event IDs: a higher n is a later event."""
    return UUID(int=(7 << 76) | n)


def snapshot(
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
    return TransactionRecorded(event_id=event_id(n), occurred_at=AT, transaction=snap)


def edited(n: int, before: TransactionSnapshot, after: TransactionSnapshot) -> TransactionEdited:
    return TransactionEdited(event_id=event_id(n), occurred_at=AT, before=before, after=after)


def deleted(n: int, snap: TransactionSnapshot) -> TransactionDeleted:
    return TransactionDeleted(event_id=event_id(n), occurred_at=AT, transaction=snap)


async def feed(engine: AsyncEngine, *events: DomainEvent) -> None:
    """Deliver each event to Taxation's handlers in its own transaction, like the dispatcher."""
    factory = create_session_factory(engine)
    for event in events:
        for sub in subscriptions():
            if isinstance(event, sub.event_type):
                async with factory() as session, session.begin():
                    await sub.handle(event, HandlerContext(session, FixedClock(AT)))

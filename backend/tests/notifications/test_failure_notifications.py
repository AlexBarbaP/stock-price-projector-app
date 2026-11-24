"""Seam: price update and provider failures become notifications, real Postgres.

Events go through the marketdata outbox and the real dispatcher; the notifications handlers read
Symbol names through the real `SqlMarketdataApi`.
"""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.api import PriceUpdateFailed, ProviderUnavailable
from app.marketdata.domain.symbol import Symbol
from app.notifications.adapters.inbound.events import subscriptions
from app.platform.clock import FixedClock
from app.platform.events.dispatcher import Dispatcher
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.ids import SequentialIdGenerator
from app.platform.settings import Settings
from app.ports.events import DomainEvent, HandlerContext
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import EUR, FAKE_ISIN, OTHER_FAKE_ISIN

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)
SETTINGS = Settings(db_password="test", events_dispatcher_enabled=False)
FIRST = UUID(int=1)
SECOND = UUID(int=2)
Row = tuple[str, str, str, str, str | None, str | None]


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE marketdata.symbol, marketdata.outbox, marketdata.outbox_delivery,"
                " marketdata.inbox"
            )
        )
        await conn.execute(text("TRUNCATE notifications.notification, notifications.inbox"))
        await conn.execute(text("TRUNCATE notifications.outbox, notifications.outbox_delivery"))
    factory = async_sessionmaker(eng, expire_on_commit=False)
    async with factory() as session, session.begin():
        repo = SqlSymbolRepository(session)
        await repo.add(
            Symbol(SymbolId(FIRST), ISIN(FAKE_ISIN), "XETR", "AAA.DE", "Alpha Fund", EUR)
        )
        await repo.add(
            Symbol(SymbolId(SECOND), ISIN(OTHER_FAKE_ISIN), "XETR", "BBB.DE", "Beta Fund", EUR)
        )
    yield eng
    await eng.dispose()


def _dispatcher(engine: AsyncEngine) -> Dispatcher:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    clock = FixedClock(AT)
    return Dispatcher(
        factory,
        clock,
        SETTINGS,
        ["marketdata", "notifications"],
        subscriptions(SqlMarketdataApi(factory, clock)),
        ids=SequentialIdGenerator(),
    )


async def _publish(engine: AsyncEngine, *events: DomainEvent) -> None:
    async with AsyncSession(engine) as session, session.begin():
        await OutboxEventPublisher(session, "marketdata").publish_all(events)


async def _notifications(engine: AsyncEngine) -> list[Row]:
    async with AsyncSession(engine) as session:
        rows = await session.execute(
            text(
                "SELECT kind, severity, title, message, link_screen, link_id"
                " FROM notifications.notification"
            )
        )
        return [(r.kind, r.severity, r.title, r.message, r.link_screen, r.link_id) for r in rows]


def _failed(
    scope: str, ids: list[UUID], reason: str, data_as_of: date | None, n: int = 10
) -> PriceUpdateFailed:
    return PriceUpdateFailed(
        event_id=UUID(int=n),
        occurred_at=AT,
        scope=scope,
        symbol_ids=ids,
        reason=reason,
        data_as_of=data_as_of,
    )


async def test_a_failed_daily_run_creates_one_notification_naming_the_symbols(
    engine: AsyncEngine,
):
    dispatcher = _dispatcher(engine)
    await _publish(
        engine, _failed("job_run", [FIRST, SECOND], "provider_unavailable", date(2026, 11, 20))
    )

    await dispatcher.run_once()
    await dispatcher.run_once()

    [(kind, severity, title, message, screen, link_id)] = await _notifications(engine)
    assert (kind, severity) == ("price_update_failed", "warning")
    assert title == "Price update failed — using stored data"
    assert "Alpha Fund" in message
    assert "Beta Fund" in message
    assert "2026-11-20" in message
    assert (screen, link_id) == ("symbols", None)


async def test_redelivering_the_event_creates_no_duplicate(engine: AsyncEngine):
    clock = FixedClock(AT)
    event = _failed("job_run", [FIRST], "provider_error", None)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    [subscription] = [
        s
        for s in subscriptions(SqlMarketdataApi(factory, clock))
        if s.event_type is PriceUpdateFailed
    ]
    handler = subscription.handle

    for _ in range(2):
        async with AsyncSession(engine) as session, session.begin():
            await handler(event, HandlerContext(session, clock))

    [(_, _, _, message, screen, link_id)] = await _notifications(engine)
    assert (screen, link_id) == ("symbol", str(FIRST))
    assert "Alpha Fund" in message


async def test_a_failed_backfill_links_to_that_symbol(engine: AsyncEngine):
    await _publish(engine, _failed("backfill", [SECOND], "provider_error", None))

    await _dispatcher(engine).run_once()

    [(kind, _, _, message, screen, link_id)] = await _notifications(engine)
    assert kind == "price_update_failed"
    assert "Beta Fund" in message
    assert (screen, link_id) == ("symbol", str(SECOND))


@pytest.mark.parametrize(
    ("reason", "expected"),
    [("circuit_open", "keeps failing"), ("budget_exhausted", "daily request budget")],
)
async def test_provider_unavailable_creates_one_notification_with_the_reason(
    engine: AsyncEngine, reason: str, expected: str
):
    until = datetime(2026, 11, 24, 10, 15, tzinfo=UTC)
    await _publish(
        engine,
        ProviderUnavailable(event_id=UUID(int=20), occurred_at=AT, reason=reason, until=until),
    )
    dispatcher = _dispatcher(engine)

    await dispatcher.run_once()
    await dispatcher.run_once()

    [(kind, severity, title, message, screen, _)] = await _notifications(engine)
    assert (kind, severity, title) == ("provider_unavailable", "warning", "Market data unavailable")
    assert expected in message
    assert "2026-11-24 10:15 UTC" in message
    assert screen is None


async def test_provider_unavailable_without_a_retry_time_says_later(engine: AsyncEngine):
    await _publish(
        engine,
        ProviderUnavailable(
            event_id=UUID(int=21), occurred_at=AT, reason="circuit_open", until=None
        ),
    )

    await _dispatcher(engine).run_once()

    [(_, _, _, message, _, _)] = await _notifications(engine)
    assert "later" in message

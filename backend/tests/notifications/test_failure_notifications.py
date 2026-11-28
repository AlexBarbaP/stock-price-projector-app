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
from app.marketdata.adapters.outbound.provider_notices import OutboxProviderNotices
from app.marketdata.adapters.outbound.resilience import Resilience
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.api import (
    FailureReason,
    PriceUpdateFailed,
    ProviderUnavailable,
    UnavailableReason,
)
from app.marketdata.application.errors import ProviderUnavailableError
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
from app.valuation.application.api import ValuationLabelChanged
from app.valuation.domain.valuation import ValuationLabel
from tests.marketdata.fakes import EUR, FAKE_ISIN, OTHER_FAKE_ISIN
from tests.support.events import clear_event_tables
from tests.support.n_plus_one import query_budget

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
    await clear_event_tables(eng)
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


async def _deliver(dispatcher: Dispatcher) -> None:
    with query_budget():
        await dispatcher.run_once()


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
    scope: str, ids: list[UUID], reason: FailureReason, data_as_of: date | None, n: int = 10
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
        engine,
        _failed("job_run", [FIRST, SECOND], FailureReason.PROVIDER_UNAVAILABLE, date(2026, 11, 20)),
    )

    await _deliver(dispatcher)
    await _deliver(dispatcher)

    [(kind, severity, title, message, screen, link_id)] = await _notifications(engine)
    assert (kind, severity) == ("price_update_failed", "warning")
    assert title == "Price update failed — using stored data"
    assert "Alpha Fund" in message
    assert "Beta Fund" in message
    assert "2026-11-20" in message
    assert (screen, link_id) == ("market_data_settings", None)


async def test_redelivering_the_event_creates_no_duplicate(engine: AsyncEngine):
    clock = FixedClock(AT)
    event = _failed("job_run", [FIRST], FailureReason.PROVIDER_ERROR, None)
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
    assert (screen, link_id) == ("market_data_settings", None)
    assert "Alpha Fund" in message


async def test_redelivering_a_label_change_creates_one_notification(engine: AsyncEngine):
    clock = FixedClock(AT)
    event = ValuationLabelChanged(
        event_id=UUID(int=20),
        occurred_at=AT,
        symbol_id=FIRST,
        old_label=ValuationLabel.ON_PRICE,
        new_label=ValuationLabel.OVERPRICED,
        score=12,
        last_price_date=date(2026, 11, 24),
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    [subscription] = [
        s
        for s in subscriptions(SqlMarketdataApi(factory, clock))
        if s.event_type is ValuationLabelChanged
    ]

    for _ in range(2):
        async with AsyncSession(engine) as session, session.begin():
            await subscription.handle(event, HandlerContext(session, clock))

    assert len(await _notifications(engine)) == 1


async def test_a_failed_backfill_links_to_the_market_data_settings(engine: AsyncEngine):
    await _publish(engine, _failed("backfill", [SECOND], FailureReason.PROVIDER_ERROR, None))

    await _deliver(_dispatcher(engine))

    [(kind, _, _, message, screen, link_id)] = await _notifications(engine)
    assert kind == "price_update_failed"
    assert "Beta Fund" in message
    assert (screen, link_id) == ("market_data_settings", None)


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        (FailureReason.BUDGET_EXHAUSTED, "daily request budget"),
        (FailureReason.CIRCUIT_OPEN, "calls are paused"),
    ],
)
async def test_a_refused_price_update_names_the_refusal(
    engine: AsyncEngine, reason: FailureReason, expected: str
):
    await _publish(engine, _failed("backfill", [FIRST], reason, None))

    await _deliver(_dispatcher(engine))

    [(_, _, _, message, _, _)] = await _notifications(engine)
    assert expected in message
    assert "could not be reached" not in message


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        (UnavailableReason.CIRCUIT_OPEN, "keeps failing"),
        (UnavailableReason.BUDGET_EXHAUSTED, "daily request budget"),
    ],
)
async def test_provider_unavailable_creates_one_notification_with_the_reason(
    engine: AsyncEngine, reason: UnavailableReason, expected: str
):
    until = datetime(2026, 11, 24, 10, 15, tzinfo=UTC)
    await _publish(
        engine,
        ProviderUnavailable(event_id=UUID(int=20), occurred_at=AT, reason=reason, until=until),
    )
    dispatcher = _dispatcher(engine)

    await _deliver(dispatcher)
    await _deliver(dispatcher)

    [(kind, severity, title, message, screen, _)] = await _notifications(engine)
    assert (kind, severity, title) == ("provider_unavailable", "warning", "Provider limit reached")
    assert expected in message
    assert "2026-11-24 11:15 (Amsterdam time)" in message
    assert screen == "market_data_settings"


async def test_provider_unavailable_without_a_retry_time_says_later(engine: AsyncEngine):
    await _publish(
        engine,
        ProviderUnavailable(
            event_id=UUID(int=21), occurred_at=AT, reason=UnavailableReason.CIRCUIT_OPEN, until=None
        ),
    )

    await _deliver(_dispatcher(engine))

    [(_, _, _, message, _, _)] = await _notifications(engine)
    assert "later" in message


async def test_a_backfill_with_no_history_says_so_and_carries_the_failure_date(
    engine: AsyncEngine,
):
    await _publish(engine, _failed("backfill", [FIRST], FailureReason.NO_HISTORY, None))

    await _deliver(_dispatcher(engine))

    [(_, _, _, message, _, _)] = await _notifications(engine)
    assert "no price history" in message
    assert "2026-11-24" in message


async def test_a_removed_symbol_is_named_as_removed(engine: AsyncEngine):
    gone = UUID(int=99)
    await _publish(engine, _failed("job_run", [FIRST, gone], FailureReason.PROVIDER_ERROR, None))

    await _deliver(_dispatcher(engine))

    [(_, _, _, message, screen, _)] = await _notifications(engine)
    assert "Alpha Fund" in message
    assert "1 removed Symbol" in message
    assert screen == "market_data_settings"


async def test_a_single_removed_symbol_still_links_to_the_market_data_settings(engine: AsyncEngine):
    await _publish(engine, _failed("backfill", [UUID(int=99)], FailureReason.PROVIDER_ERROR, None))

    await _deliver(_dispatcher(engine))

    [(_, _, _, message, screen, link_id)] = await _notifications(engine)
    assert "1 removed Symbol" in message
    assert (screen, link_id) == ("market_data_settings", None)


class _SpentBudget:
    async def try_consume(self, day: date) -> bool:
        return False


async def test_a_spent_budget_in_resilience_reaches_a_notification(engine: AsyncEngine):
    factory = async_sessionmaker(engine, expire_on_commit=False)
    clock = FixedClock(AT)
    resilience = Resilience(
        clock,
        budget=_SpentBudget(),
        notices=OutboxProviderNotices(factory, clock, SequentialIdGenerator(), lambda: None),
    )

    async def call() -> None:
        raise AssertionError("the budget refuses before the call")

    with pytest.raises(ProviderUnavailableError):
        await resilience.run(call)
    await _deliver(_dispatcher(engine))

    [(kind, _, _, message, _, _)] = await _notifications(engine)
    assert kind == "provider_unavailable"
    assert "daily request budget" in message
    assert "2026-11-25 00:00 (Amsterdam time)" in message


async def test_an_alert_published_before_the_handlers_existed_is_not_replayed(
    engine: AsyncEngine,
):
    await _publish(
        engine,
        ProviderUnavailable(
            event_id=UUID(int=22), occurred_at=AT, reason=UnavailableReason.CIRCUIT_OPEN, until=None
        ),
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    await Dispatcher(
        factory, FixedClock(AT), SETTINGS, ["marketdata", "notifications"], []
    ).run_once()

    await _deliver(_dispatcher(engine))

    assert await _notifications(engine) == []

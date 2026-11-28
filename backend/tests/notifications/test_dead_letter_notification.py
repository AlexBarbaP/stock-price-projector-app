"""Seam 1 (spec 02, ticket 03): a dead letter becomes a notification, real Postgres.

A throwaway publisher schema holds a test-only event whose handler always fails; the real
`notifications` schema (migrated) holds the notification the dead letter raises.
"""

from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from typing import ClassVar
from uuid import UUID

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.notifications.adapters.inbound.events import subscriptions
from app.platform.clock import FixedClock
from app.platform.events.dispatcher import Dispatcher
from app.platform.events.migration import create_event_tables
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.ids import SequentialIdGenerator
from app.platform.settings import Settings
from app.ports.events import DomainEvent, EventDeadLettered, HandlerContext, subscribe
from tests.notifications.fakes import NoSymbolsMarketdata
from tests.support.events import clear_event_tables

# The dead-letter handler reads no Symbols.
NO_MARKETDATA = NoSymbolsMarketdata()
PUBLISHER = "deadletter_pub"
AT = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)
SETTINGS = Settings(db_password="test", events_dispatcher_enabled=False)
BEYOND_ANY_BACKOFF = timedelta(seconds=SETTINGS.events_backoff_cap_seconds + 1)


class ThingRecorded(DomainEvent):
    event_type: ClassVar[str] = "deadletter_pub.ThingRecorded"


class HandlerBrokeError(RuntimeError):
    pass


async def _always_fails(event: DomainEvent, ctx: HandlerContext) -> None:
    raise HandlerBrokeError


FAILING = subscribe(ThingRecorded, "deadletter_pub.always_fails", PUBLISHER, _always_fails)


def _event_tables_in(schema: str) -> Callable[[Connection], None]:
    return lambda conn: create_event_tables(schema, conn)


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE notifications.notification"))
        await conn.execute(text("TRUNCATE notifications.outbox, notifications.outbox_delivery"))
        await conn.execute(text("TRUNCATE notifications.inbox"))
        await conn.execute(text(f'DROP SCHEMA IF EXISTS "{PUBLISHER}" CASCADE'))
        await conn.execute(text(f'CREATE SCHEMA "{PUBLISHER}"'))
        await conn.run_sync(_event_tables_in(PUBLISHER))
    yield eng
    async with eng.begin() as conn:
        await conn.execute(text(f'DROP SCHEMA "{PUBLISHER}" CASCADE'))
    await clear_event_tables(eng)
    await eng.dispose()


def _dispatcher(engine: AsyncEngine, clock: FixedClock) -> Dispatcher:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    return Dispatcher(
        factory,
        clock,
        SETTINGS,
        [PUBLISHER, "notifications"],
        [FAILING, *subscriptions(NO_MARKETDATA)],
        ids=SequentialIdGenerator(),
    )


async def _publish(engine: AsyncEngine, *events: DomainEvent) -> None:
    async with AsyncSession(engine) as session, session.begin():
        await OutboxEventPublisher(session, PUBLISHER).publish_all(events)


async def _notifications(
    engine: AsyncEngine,
) -> list[tuple[str, str, str, str, str | None, str | None]]:
    async with AsyncSession(engine) as session:
        rows = await session.execute(
            text(
                "SELECT kind, severity, title, message, link_screen, reference"
                " FROM notifications.notification"
            )
        )
        return [(r.kind, r.severity, r.title, r.message, r.link_screen, r.reference) for r in rows]


async def test_a_handler_that_keeps_failing_ends_as_one_notification(engine: AsyncEngine):
    clock = FixedClock(AT)
    dispatcher = _dispatcher(engine, clock)
    dead_id = UUID("12345678-1234-5678-1234-567812345678")
    dead_event = ThingRecorded(event_id=dead_id, occurred_at=AT)
    await _publish(engine, dead_event)

    for _ in range(SETTINGS.events_max_attempts):
        await dispatcher.run_once()
        clock.advance(BEYOND_ANY_BACKOFF)
    # The last attempt in the loop dead-letters the event and writes `EventDeadLettered` to the
    # outbox; this extra pass delivers that dead letter to the notifications handler.
    await dispatcher.run_once()

    [(kind, severity, title, message, link, reference)] = await _notifications(engine)
    assert (kind, severity) == ("event_dead_lettered", "error")
    assert title == "Background task failed after retries"
    assert "deadletter_pub" in message
    assert "deadletter_pub.ThingRecorded" in message
    assert "12345678" in message
    assert "1234-5678" not in message
    assert link is None
    assert reference == "12345678"


async def test_handling_the_same_dead_letter_twice_still_gives_one_notification(
    engine: AsyncEngine,
):
    clock = FixedClock(AT)
    letter = EventDeadLettered(
        event_id=UUID(int=77),
        occurred_at=AT,
        publisher_module=PUBLISHER,
        dead_event_type=ThingRecorded.event_type,
        dead_event_id=UUID(int=5),
        handler_name="deadletter_pub.always_fails",
        attempts=5,
    )
    [subscription] = [
        s
        for s in subscriptions(NO_MARKETDATA)
        if s.handler_name == "notifications.raise_on_dead_letter"
    ]

    for _ in range(2):
        # Past the dispatcher's inbox: the handler itself must also be idempotent.
        async with AsyncSession(engine) as session, session.begin():
            await subscription.handle(letter, HandlerContext(session, clock))

    assert len(await _notifications(engine)) == 1

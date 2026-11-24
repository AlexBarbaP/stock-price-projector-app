"""Seam 1 (spec 02): publishing a domain event through the outbox, against a real Postgres.

A throwaway schema gets the event tables from `create_event_tables`; the events are a test-only
class, so no production module publishes fake events.
"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import ClassVar
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.platform.events.migration import create_event_tables
from app.platform.events.outbox import (
    DuplicateEventTypeError,
    EventTypeRegistry,
    OutboxEventPublisher,
    UnknownEventTypeError,
)
from app.platform.events.tables import tables_for
from app.ports.events import DomainEvent, EventPublisher

SCHEMA = "outbox_proof"
AT = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)


class ThingRecorded(DomainEvent):
    event_type: ClassVar[str] = "outbox_proof.ThingRecorded"
    thing_id: UUID
    kind: str


registry = EventTypeRegistry()
registry.register(ThingRecorded)


@pytest.fixture
async def engine(postgres_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(postgres_url)
    async with eng.begin() as conn:
        await conn.execute(text(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE'))
        await conn.execute(text(f'CREATE SCHEMA "{SCHEMA}"'))
        await conn.run_sync(lambda c: create_event_tables(SCHEMA, c))
    yield eng
    async with eng.begin() as conn:
        await conn.execute(text(f'DROP SCHEMA "{SCHEMA}" CASCADE'))
    await eng.dispose()


def _event(n: int, at: datetime = AT) -> ThingRecorded:
    return ThingRecorded(event_id=UUID(int=n), occurred_at=at, thing_id=UUID(int=100 + n), kind="a")


async def _stored(engine: AsyncEngine) -> list[DomainEvent]:
    outbox = tables_for(SCHEMA).outbox
    async with AsyncSession(engine) as session:
        rows = (
            await session.execute(
                select(outbox.c.event_type, outbox.c.payload).order_by(
                    outbox.c.occurred_at, outbox.c.event_id
                )
            )
        ).all()
    return [registry.load(row.event_type, row.payload) for row in rows]


async def test_a_committed_event_is_stored_in_the_outbox(engine: AsyncEngine):
    event = _event(1)

    async with AsyncSession(engine) as session, session.begin():
        publisher: EventPublisher = OutboxEventPublisher(session, SCHEMA)
        await publisher.publish(event)

    assert await _stored(engine) == [event]


async def test_a_rolled_back_event_is_not_stored(engine: AsyncEngine):
    class ChangeFailedError(Exception):
        pass

    with pytest.raises(ChangeFailedError):
        async with AsyncSession(engine) as session, session.begin():
            await OutboxEventPublisher(session, SCHEMA).publish(_event(1))
            raise ChangeFailedError

    assert await _stored(engine) == []


async def test_events_of_one_transaction_keep_their_order(engine: AsyncEngine):
    later, earlier, same_time = (
        _event(1, AT + timedelta(seconds=1)),
        _event(3, AT),
        _event(2, AT),
    )

    async with AsyncSession(engine) as session, session.begin():
        publisher = OutboxEventPublisher(session, SCHEMA)
        for event in (later, earlier, same_time):
            await publisher.publish(event)

    assert await _stored(engine) == [same_time, earlier, later]


async def test_the_wake_up_signal_fires_once_only_after_commit(engine: AsyncEngine):
    woken: list[str] = []

    async with AsyncSession(engine) as session, session.begin():
        publisher = OutboxEventPublisher(session, SCHEMA, on_commit=lambda: woken.append("wake"))
        await publisher.publish(_event(1))
        await publisher.publish(_event(2))
        await session.flush()
        assert woken == []

    assert woken == ["wake"]


async def test_the_wake_up_signal_does_not_fire_on_rollback(engine: AsyncEngine):
    woken: list[str] = []

    async with AsyncSession(engine) as session:
        async with session.begin():
            publisher = OutboxEventPublisher(
                session, SCHEMA, on_commit=lambda: woken.append("wake")
            )
            await publisher.publish(_event(1))
            await session.rollback()
        async with session.begin():
            pass  # a later commit on the same session wrote no events

    assert woken == []


async def test_a_released_savepoint_does_not_fire_the_wake_up_before_the_commit(
    engine: AsyncEngine,
):
    woken: list[str] = []

    async with AsyncSession(engine) as session, session.begin():
        publisher = OutboxEventPublisher(session, SCHEMA, on_commit=lambda: woken.append("wake"))
        await publisher.publish(_event(1))
        async with session.begin_nested():
            await session.execute(text("SELECT 1"))
        assert woken == []

    assert woken == ["wake"]
    assert await _stored(engine) == [_event(1)]


async def test_a_rolled_back_savepoint_does_not_drop_the_wake_up(engine: AsyncEngine):
    woken: list[str] = []

    async with AsyncSession(engine) as session, session.begin():
        publisher = OutboxEventPublisher(session, SCHEMA, on_commit=lambda: woken.append("wake"))
        await publisher.publish(_event(1))
        savepoint = await session.begin_nested()
        await session.execute(text("SELECT 1"))
        await savepoint.rollback()
        assert woken == []

    assert woken == ["wake"]
    assert await _stored(engine) == [_event(1)]


async def test_a_rollback_after_a_savepoint_still_drops_the_wake_up(engine: AsyncEngine):
    woken: list[str] = []

    async with AsyncSession(engine) as session:
        async with session.begin():
            publisher = OutboxEventPublisher(
                session, SCHEMA, on_commit=lambda: woken.append("wake")
            )
            await publisher.publish(_event(1))
            async with session.begin_nested():
                await session.execute(text("SELECT 1"))
            await session.rollback()
        async with session.begin():
            pass

    assert woken == []
    assert await _stored(engine) == []


def test_an_event_class_without_an_event_type_fails_when_defined():
    with pytest.raises(TypeError, match="event_type"):

        class Nameless(DomainEvent):  # pyright: ignore[reportUnusedClass] - must fail at definition
            thing_id: UUID


def test_an_event_class_inheriting_its_event_type_fails_when_defined():
    with pytest.raises(TypeError, match="event_type"):

        class Child(ThingRecorded):  # pyright: ignore[reportUnusedClass] - must fail at definition
            pass


def test_the_registry_refuses_a_duplicate_event_type():
    class Impostor(DomainEvent):
        event_type: ClassVar[str] = ThingRecorded.event_type

    with pytest.raises(DuplicateEventTypeError):
        registry.register(Impostor)


def test_an_abstract_event_base_may_skip_event_type_but_its_concrete_events_may_not():
    class SharedBase(DomainEvent, abstract=True):
        thing_id: UUID

    class Concrete(SharedBase):
        event_type: ClassVar[str] = "outbox_proof.Concrete"

    assert Concrete(event_id=UUID(int=1), occurred_at=AT, thing_id=UUID(int=2)).thing_id.int == 2
    with pytest.raises(TypeError, match="event_type"):

        class Nameless(SharedBase):  # pyright: ignore[reportUnusedClass] - must fail at definition
            pass


def test_an_event_refuses_a_naive_occurred_at():
    with pytest.raises(ValidationError, match="occurred_at"):
        _event(1, at=datetime(2026, 11, 23, 9, 30))


def test_the_registry_refuses_an_unknown_event_type():
    with pytest.raises(UnknownEventTypeError):
        registry.load("outbox_proof.Unknown", {})

"""Seam 1 (spec 02): delivering outbox events through `Dispatcher.run_once()`, real Postgres.

A throwaway publisher schema and a throwaway subscriber schema get the event tables from
`create_event_tables`; the subscriber also gets an `effect` table its handlers write to, without a
unique key, so a repeated effect would show. Time comes from a `FixedClock`.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar
from uuid import UUID

import pytest
from fastapi import FastAPI
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import (
    Column,
    Connection,
    MetaData,
    Table,
    Text,
    Uuid,
    event,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.platform.app_factory import create_app
from app.platform.clock import FixedClock
from app.platform.events.dispatcher import BATCH_SIZE, Dispatcher, DispatchReport, _Outcome  # pyright: ignore[reportPrivateUsage]
from app.platform.events.migration import create_event_tables
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.events.tables import tables_for
from app.platform.logging import configure_logging
from app.platform.settings import Settings
from app.ports.events import (
    DomainEvent,
    EventDeadLettered,
    HandlerContext,
    Subscription,
    subscribe,
    subscribe_many,
)
from tests.support.n_plus_one import query_budget

PUBLISHER = "dispatch_pub"
SUBSCRIBER = "dispatch_sub"
AT = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)
SETTINGS = Settings(db_password="test", events_dispatcher_enabled=False)

effect = Table(
    "effect",
    MetaData(schema=SUBSCRIBER),
    Column("event_id", Uuid(), nullable=False),
    Column("handler_name", Text(), nullable=False),
)


class ThingRecorded(DomainEvent):
    event_type: ClassVar[str] = "dispatch_pub.ThingRecorded"
    thing_id: UUID


class OtherThing(DomainEvent):
    event_type: ClassVar[str] = "dispatch_pub.OtherThing"


def _event_tables_in(schema: str) -> Callable[[Connection], None]:
    return lambda conn: create_event_tables(schema, conn)


@pytest.fixture
async def engine(postgres_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(postgres_url)
    async with eng.begin() as conn:
        for schema in (PUBLISHER, SUBSCRIBER):
            await conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
            await conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            await conn.run_sync(_event_tables_in(schema))
        await conn.run_sync(effect.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        for schema in (PUBLISHER, SUBSCRIBER):
            await conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    await eng.dispose()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(AT)


def _event(n: int) -> ThingRecorded:
    return ThingRecorded(event_id=UUID(int=n), occurred_at=AT, thing_id=UUID(int=100 + n))


async def _record_effect(event: DomainEvent, ctx: HandlerContext, name: str) -> None:
    await ctx.session.execute(insert(effect).values(event_id=event.event_id, handler_name=name))


def _recording(name: str, *, catch_up: bool = False) -> Subscription[Any]:
    async def handle(event: DomainEvent, ctx: HandlerContext) -> None:
        await _record_effect(event, ctx, name)

    return subscribe(ThingRecorded, name, SUBSCRIBER, handle, catch_up=catch_up)


class FlakyError(RuntimeError):
    pass


def _failing(name: str, failures: int) -> Subscription[Any]:
    """Writes its effect, then raises on its first `failures` calls (the write is rolled back)."""
    calls = [0]

    async def handle(event: DomainEvent, ctx: HandlerContext) -> None:
        calls[0] += 1
        await _record_effect(event, ctx, name)
        if calls[0] <= failures:
            raise FlakyError("handler broke")

    return subscribe(ThingRecorded, name, SUBSCRIBER, handle)


def _dispatcher(engine: AsyncEngine, clock: FixedClock, *subs: Subscription[Any]) -> Dispatcher:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    return Dispatcher(factory, clock, SETTINGS, [PUBLISHER, SUBSCRIBER], list(subs))


async def _publish(engine: AsyncEngine, *events: DomainEvent) -> None:
    async with AsyncSession(engine) as session, session.begin():
        publisher = OutboxEventPublisher(session, PUBLISHER)
        for event in events:
            await publisher.publish(event)


async def _effects(engine: AsyncEngine) -> list[tuple[UUID, str]]:
    async with AsyncSession(engine) as session:
        rows = await session.execute(
            select(effect.c.event_id, effect.c.handler_name).order_by(
                effect.c.event_id, effect.c.handler_name
            )
        )
        return [(row.event_id, row.handler_name) for row in rows]


async def test_a_committed_event_is_delivered_once(engine: AsyncEngine, clock: FixedClock):
    await _publish(engine, _event(1))
    dispatcher = _dispatcher(engine, clock, _recording("sub.a"))

    first = await dispatcher.run_once()
    second = await dispatcher.run_once()

    assert first == DispatchReport(delivered=1, retried=0, dead_lettered=0)
    assert second == DispatchReport(delivered=0, retried=0, dead_lettered=0)
    assert await _effects(engine) == [(UUID(int=1), "sub.a")]


async def test_a_rolled_back_event_is_never_delivered(engine: AsyncEngine, clock: FixedClock):
    class ChangeFailedError(Exception):
        pass

    with pytest.raises(ChangeFailedError):
        async with AsyncSession(engine) as session, session.begin():
            await OutboxEventPublisher(session, PUBLISHER).publish(_event(1))
            raise ChangeFailedError

    report = await _dispatcher(engine, clock, _recording("sub.a")).run_once()

    assert report == DispatchReport()
    assert await _effects(engine) == []


async def test_an_event_committed_while_no_dispatcher_runs_is_delivered_after_restart(
    engine: AsyncEngine, clock: FixedClock
):
    crashed = _dispatcher(engine, clock, _recording("sub.a"))
    await _publish(engine, _event(1))
    del crashed  # the process died between the commit and the dispatch

    report = await _dispatcher(engine, clock, _recording("sub.a")).run_once()

    assert report.delivered == 1
    assert await _effects(engine) == [(UUID(int=1), "sub.a")]


async def test_each_subscribed_handler_gets_the_event(engine: AsyncEngine, clock: FixedClock):
    await _publish(engine, _event(1))

    report = await _dispatcher(engine, clock, _recording("sub.a"), _recording("sub.b")).run_once()

    assert report.delivered == 2
    assert await _effects(engine) == [(UUID(int=1), "sub.a"), (UUID(int=1), "sub.b")]


async def test_an_event_without_subscribers_is_not_delivered(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, OtherThing(event_id=UUID(int=1), occurred_at=AT))

    report = await _dispatcher(engine, clock, _recording("sub.a")).run_once()

    assert report == DispatchReport()


async def test_a_failing_handler_is_retried_only_after_its_backoff(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1))
    dispatcher = _dispatcher(engine, clock, _failing("sub.flaky", failures=2))

    assert await dispatcher.run_once() == DispatchReport(retried=1)  # attempt 1 fails
    assert await dispatcher.run_once() == DispatchReport()  # backoff 1 s not passed
    clock.advance(timedelta(seconds=1))
    assert await dispatcher.run_once() == DispatchReport(retried=1)  # attempt 2 fails
    clock.advance(timedelta(seconds=1))
    assert await dispatcher.run_once() == DispatchReport()  # backoff 2 s not passed
    clock.advance(timedelta(seconds=1))
    assert await dispatcher.run_once() == DispatchReport(delivered=1)  # attempt 3 succeeds

    assert await _effects(engine) == [(UUID(int=1), "sub.flaky")]


async def test_one_failing_handler_does_not_block_the_others(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1), _event(2))
    dispatcher = _dispatcher(engine, clock, _failing("sub.broken", 99), _recording("sub.ok"))

    report = await dispatcher.run_once()

    assert report == DispatchReport(delivered=2, retried=2)
    assert await _effects(engine) == [(UUID(int=1), "sub.ok"), (UUID(int=2), "sub.ok")]


async def test_a_failed_delivery_keeps_only_the_error_class_name(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1))

    await _dispatcher(engine, clock, _failing("sub.broken", 99)).run_once()

    delivery = tables_for(PUBLISHER).outbox_delivery
    async with AsyncSession(engine) as session:
        kinds = (await session.scalars(select(delivery.c.last_error_kind))).all()
    assert kinds == ["FlakyError"]


async def _run_until_settled(dispatcher: Dispatcher, clock: FixedClock) -> DispatchReport:
    total = DispatchReport()
    for _ in range(20):
        total += await dispatcher.run_once()
        clock.advance(timedelta(minutes=5))
    return total


async def _dead_letters(engine: AsyncEngine) -> list[DomainEvent]:
    outbox = tables_for(PUBLISHER).outbox
    async with AsyncSession(engine) as session:
        rows = await session.execute(
            select(outbox.c.payload).where(outbox.c.event_type == EventDeadLettered.event_type)
        )
        return [EventDeadLettered.model_validate(row.payload) for row in rows]


async def test_an_always_failing_handler_is_dead_lettered_after_five_attempts(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1))
    dispatcher = _dispatcher(engine, clock, _failing("sub.broken", 99))

    reports: list[DispatchReport] = []
    for _ in range(5):
        reports.append(await dispatcher.run_once())
        clock.advance(timedelta(minutes=5))

    assert reports == [DispatchReport(retried=1)] * 4 + [DispatchReport(dead_lettered=1)]
    letters = await _dead_letters(engine)
    assert [
        (e.publisher_module, e.dead_event_type, e.dead_event_id, e.handler_name, e.attempts)
        for e in letters
        if isinstance(e, EventDeadLettered)
    ] == [(PUBLISHER, ThingRecorded.event_type, UUID(int=1), "sub.broken", 5)]
    clock.advance(timedelta(days=1))
    assert await dispatcher.run_once() == DispatchReport()  # dead is never retried
    assert await _effects(engine) == []


async def test_a_dead_lettered_dead_letter_is_not_published_again(
    engine: AsyncEngine, clock: FixedClock
):
    async def broken(event: DomainEvent, ctx: HandlerContext) -> None:
        raise FlakyError("dead-letter handler broke")

    await _publish(engine, _event(1))
    dispatcher = _dispatcher(
        engine,
        clock,
        _failing("sub.broken", 99),
        subscribe(EventDeadLettered, "sub.dead_letters", SUBSCRIBER, broken),
    )

    total = await _run_until_settled(dispatcher, clock)

    assert total.dead_lettered == 2
    assert len(await _dead_letters(engine)) == 1


async def test_a_crash_after_the_handler_committed_does_not_repeat_its_effect(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1))
    await _dispatcher(engine, clock, _recording("sub.a")).run_once()
    # Simulate the crash: the subscriber transaction committed, the delivery was never marked.
    delivery = tables_for(PUBLISHER).outbox_delivery
    async with AsyncSession(engine) as session, session.begin():
        await session.execute(update(delivery).values(status="pending", attempts=0))

    report = await _dispatcher(engine, clock, _recording("sub.a")).run_once()

    assert report == DispatchReport(delivered=1)
    assert await _effects(engine) == [(UUID(int=1), "sub.a")]


async def test_run_once_stays_within_the_query_budget(engine: AsyncEngine, clock: FixedClock):
    seen: list[tuple[UUID, str]] = []

    def _in_memory(name: str) -> Subscription[Any]:
        async def handle(event: DomainEvent, ctx: HandlerContext) -> None:
            seen.append((event.event_id, name))

        return subscribe(ThingRecorded, name, SUBSCRIBER, handle)

    await _publish(engine, *(_event(n) for n in range(1, 21)))
    dispatcher = _dispatcher(engine, clock, _in_memory("sub.a"), _in_memory("sub.b"))

    with query_budget():
        report = await dispatcher.run_once()

    assert report == DispatchReport(delivered=40)
    assert len(set(seen)) == 40


async def test_handlers_in_many_subscriber_modules_stay_within_the_query_budget(
    engine: AsyncEngine, clock: FixedClock
):
    schemas = [f"dispatch_sub_{n}" for n in range(5)]
    async with engine.begin() as conn:
        for schema in schemas:
            await conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
            await conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            await conn.run_sync(_event_tables_in(schema))
    seen: list[str] = []
    savepoints: list[str] = []

    def _count_savepoints(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        if statement.lstrip().upper().startswith("SAVEPOINT"):
            savepoints.append(statement)

    def _in_memory(schema: str) -> Subscription[Any]:
        async def handle(event: DomainEvent, ctx: HandlerContext) -> None:
            # Real work through the session, so the handler's savepoint is actually sent.
            # Schema names are test constants.
            await ctx.session.execute(text(f'SELECT count(*) FROM "{schema}".inbox'))  # noqa: S608
            seen.append(schema)

        return subscribe(ThingRecorded, f"{schema}.h", schema, handle)

    sync_engine = engine.sync_engine
    try:
        await _publish(engine, _event(1))
        factory = async_sessionmaker(engine, expire_on_commit=False)
        dispatcher = Dispatcher(
            factory, clock, SETTINGS, [PUBLISHER, *schemas], [_in_memory(s) for s in schemas]
        )
        event.listen(sync_engine, "before_cursor_execute", _count_savepoints)
        try:
            with query_budget():
                report = await dispatcher.run_once()
        finally:
            event.remove(sync_engine, "before_cursor_execute", _count_savepoints)
    finally:
        async with engine.begin() as conn:
            for schema in schemas:
                await conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))

    assert report == DispatchReport(delivered=5)
    assert sorted(seen) == schemas
    # One savepoint per handler call ran (more than the 3-run threshold) and was not counted.
    assert len(savepoints) >= 5


async def test_a_stale_outcome_is_not_recorded_twice(engine: AsyncEngine, clock: FixedClock):
    """Two dispatchers that collected the same delivery: only the first outcome counts."""
    await _publish(engine, _event(1))
    first = _dispatcher(engine, clock, _failing("sub.broken", failures=99))
    second = _dispatcher(engine, clock, _failing("sub.broken", failures=99))
    due = await first._collect(PUBLISHER, clock.now())  # pyright: ignore[reportPrivateUsage]
    assert due == []  # nothing expanded yet
    await first._expand(PUBLISHER, clock.now())  # pyright: ignore[reportPrivateUsage]
    due = await first._collect(PUBLISHER, clock.now())  # pyright: ignore[reportPrivateUsage]
    assert len(due) == 1
    outcomes = [_Outcome(d, "FlakyError", clock.now()) for d in due]

    a = await first._record(PUBLISHER, outcomes, clock.now())  # pyright: ignore[reportPrivateUsage]
    b = await second._record(PUBLISHER, outcomes, clock.now())  # pyright: ignore[reportPrivateUsage]

    assert a == DispatchReport(retried=1)
    assert b == DispatchReport()
    async with AsyncSession(engine) as session:
        attempts = (
            await session.execute(select(tables_for(PUBLISHER).outbox_delivery.c.attempts))
        ).scalar_one()
    assert attempts == 1


async def test_a_stale_dead_outcome_publishes_one_dead_letter(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1))
    first = _dispatcher(engine, clock, _failing("sub.broken", failures=99))
    second = _dispatcher(engine, clock, _failing("sub.broken", failures=99))
    await first._expand(PUBLISHER, clock.now())  # pyright: ignore[reportPrivateUsage]
    async with AsyncSession(engine) as session, session.begin():
        delivery = tables_for(PUBLISHER).outbox_delivery
        await session.execute(update(delivery).values(attempts=SETTINGS.events_max_attempts - 1))
    due = await first._collect(PUBLISHER, clock.now())  # pyright: ignore[reportPrivateUsage]
    outcomes = [_Outcome(d, "FlakyError", clock.now()) for d in due]

    await first._record(PUBLISHER, outcomes, clock.now())  # pyright: ignore[reportPrivateUsage]
    await second._record(PUBLISHER, outcomes, clock.now())  # pyright: ignore[reportPrivateUsage]

    assert len(await _dead_letters(engine)) == 1


async def test_backoff_runs_from_the_failure_time_not_the_pass_start(
    engine: AsyncEngine, clock: FixedClock
):
    async def slow_failure(event: DomainEvent, ctx: HandlerContext) -> None:
        clock.advance(timedelta(seconds=10))
        raise FlakyError("handler broke")

    await _publish(engine, _event(1))
    dispatcher = _dispatcher(
        engine, clock, subscribe(ThingRecorded, "sub.slow", SUBSCRIBER, slow_failure)
    )

    await dispatcher.run_once()

    async with AsyncSession(engine) as session:
        due_at = (
            await session.execute(select(tables_for(PUBLISHER).outbox_delivery.c.next_attempt_at))
        ).scalar_one()
    assert due_at == AT + timedelta(seconds=10) + timedelta(
        seconds=SETTINGS.events_backoff_base_seconds
    )


async def test_expanding_an_unsubscribed_backlog_counts_as_work(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, *(_event(n) for n in range(1, BATCH_SIZE + 51)))
    dispatcher = _dispatcher(engine, clock)

    assert (await dispatcher.run_once()).work_done  # first batch expanded
    assert (await dispatcher.run_once()).work_done  # the rest
    assert not (await dispatcher.run_once()).work_done  # drained


async def _redeliver(engine: AsyncEngine, event_id: UUID) -> None:
    """Make the dispatcher see an event again, as after a crash or a duplicate outbox read."""
    tables = tables_for(PUBLISHER)
    async with AsyncSession(engine) as session, session.begin():
        await session.execute(
            update(tables.outbox)
            .where(tables.outbox.c.event_id == event_id)
            .values(dispatched_at=None)
        )
        await session.execute(
            update(tables.outbox_delivery)
            .where(tables.outbox_delivery.c.event_id == event_id)
            .values(status="pending", attempts=0)
        )


async def _reset(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        for schema in (PUBLISHER, SUBSCRIBER):
            await conn.execute(
                text(f'TRUNCATE "{schema}".outbox, "{schema}".outbox_delivery, "{schema}".inbox')
            )
        await conn.execute(text(f'TRUNCATE "{SUBSCRIBER}".effect'))


@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(redeliveries=st.lists(st.integers(min_value=1, max_value=3), max_size=10))
async def test_duplicate_deliveries_leave_the_state_of_a_single_delivery(
    engine: AsyncEngine, redeliveries: list[int]
):
    await _reset(engine)
    clock = FixedClock(AT)
    await _publish(engine, _event(1), _event(2), _event(3))
    dispatcher = _dispatcher(engine, clock, _recording("sub.a"), _recording("sub.b"))
    await dispatcher.run_once()

    for n in redeliveries:
        await _redeliver(engine, UUID(int=n))
        await dispatcher.run_once()

    assert await _effects(engine) == [
        (UUID(int=1), "sub.a"),
        (UUID(int=1), "sub.b"),
        (UUID(int=2), "sub.a"),
        (UUID(int=2), "sub.b"),
        (UUID(int=3), "sub.a"),
        (UUID(int=3), "sub.b"),
    ]


async def _eventually_delivered(engine: AsyncEngine) -> list[tuple[UUID, str]]:
    for _ in range(100):
        if effects := await _effects(engine):
            return effects
        await asyncio.sleep(0.05)
    return []


async def test_the_running_dispatcher_is_woken_by_a_commit_that_wrote_events(
    engine: AsyncEngine, clock: FixedClock
):
    never_polls = SETTINGS.model_copy(update={"events_poll_interval_seconds": 3600})
    factory = async_sessionmaker(engine, expire_on_commit=False)
    dispatcher = Dispatcher(factory, clock, never_polls, [PUBLISHER], [_recording("sub.a")])
    dispatcher.start()
    try:
        await asyncio.sleep(0.05)  # the first pass found nothing; now it waits
        async with AsyncSession(engine) as session, session.begin():
            await OutboxEventPublisher(session, PUBLISHER, on_commit=dispatcher.wake).publish(
                _event(1)
            )
        assert await _eventually_delivered(engine) == [(UUID(int=1), "sub.a")]
    finally:
        await dispatcher.stop()


async def test_the_running_dispatcher_polls_for_events_without_a_wake_up(
    engine: AsyncEngine, clock: FixedClock
):
    polls_fast = SETTINGS.model_copy(update={"events_poll_interval_seconds": 0.05})
    factory = async_sessionmaker(engine, expire_on_commit=False)
    dispatcher = Dispatcher(factory, clock, polls_fast, [PUBLISHER], [_recording("sub.a")])
    dispatcher.start()
    try:
        await asyncio.sleep(0.05)
        await _publish(engine, _event(1))
        assert await _eventually_delivered(engine) == [(UUID(int=1), "sub.a")]
    finally:
        await dispatcher.stop()


def _app(postgres_url: str, *, enabled: bool) -> FastAPI:
    settings = Settings(
        db_password="test",
        database_url=postgres_url,
        events_dispatcher_enabled=enabled,
        events_poll_interval_seconds=3600,
    )
    return create_app(
        settings,
        clock=FixedClock(AT),
        event_publishers=[PUBLISHER],
        event_subscriptions=[_recording("sub.a")],
    )


async def _publish_waking(engine: AsyncEngine, wake: Callable[[], None]) -> None:
    async with AsyncSession(engine) as session, session.begin():
        await OutboxEventPublisher(session, PUBLISHER, on_commit=wake).publish(_event(1))


async def test_the_app_lifespan_runs_the_dispatcher_and_a_commit_wakes_it(
    engine: AsyncEngine, postgres_url: str
):
    app = _app(postgres_url, enabled=True)

    async with app.router.lifespan_context(app):
        await asyncio.sleep(0.05)
        await _publish_waking(engine, app.state.dispatcher.wake)
        delivered = await _eventually_delivered(engine)

    assert delivered == [(UUID(int=1), "sub.a")]


async def test_a_disabled_dispatcher_does_not_run_in_the_app_lifespan(
    engine: AsyncEngine, postgres_url: str
):
    app = _app(postgres_url, enabled=False)

    async with app.router.lifespan_context(app):
        await _publish_waking(engine, app.state.dispatcher.wake)
        await asyncio.sleep(0.3)
        assert await _effects(engine) == []

    assert await app.state.dispatcher.run_once() == DispatchReport(delivered=1)


async def test_a_payload_that_fails_validation_is_logged_without_its_values(
    engine: AsyncEngine, clock: FixedClock, capsys: pytest.CaptureFixture[str]
):
    planted = "planted-secret-value"
    await _publish(engine, _event(1))
    outbox = tables_for(PUBLISHER).outbox
    async with AsyncSession(engine) as session, session.begin():
        await session.execute(update(outbox).values(payload={"thing_id": planted}))
    configure_logging()
    capsys.readouterr()

    await _dispatcher(engine, clock, _recording("sub.ok")).run_once()

    out = capsys.readouterr().out
    assert planted not in out
    assert "input_value" not in out
    failed = [e for e in _logged_from(out) if e["event"] == "events.handler_failed"]
    assert len(failed) == 1
    assert failed[0]["stage"] == "load"
    assert "thing_id" in failed[0]["error_locations"]


def _logged_from(out: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


PLANTED = "planted-row-value"
_FAILING_STATEMENTS = {
    # Postgres echoes the failing row in DETAIL; asyncpg puts DETAIL into the exception text.
    "check-violation": (
        "INSERT INTO dispatch_sub.guarded (title, amount) VALUES (:title, -1)",
        {"title": PLANTED},
    ),
    # asyncpg echoes the rejected bound value: "invalid input for query argument $1: '...'".
    "type-mismatch": (
        "INSERT INTO dispatch_sub.guarded (title, amount) VALUES ('t', :amount)",
        {"amount": PLANTED},
    ),
}


_SQLSTATES = {"check-violation": "23514", "type-mismatch": "22000"}


@pytest.mark.parametrize("failure", sorted(_FAILING_STATEMENTS))
async def test_a_database_error_in_a_handler_is_logged_without_row_or_parameter_values(
    engine: AsyncEngine, clock: FixedClock, capsys: pytest.CaptureFixture[str], failure: str
):
    async with engine.begin() as conn:
        await conn.execute(
            text(
                f"CREATE TABLE {SUBSCRIBER}.guarded "
                "(title text NOT NULL, amount integer NOT NULL CHECK (amount > 0))"
            )
        )
    statement, params = _FAILING_STATEMENTS[failure]

    async def handle(event: DomainEvent, ctx: HandlerContext) -> None:
        await ctx.session.execute(text(statement), params)

    await _publish(engine, _event(1))
    configure_logging()
    capsys.readouterr()

    report = await _dispatcher(
        engine, clock, subscribe(ThingRecorded, "sub.db", SUBSCRIBER, handle)
    ).run_once()

    out = capsys.readouterr().out
    assert report.retried == 1
    assert PLANTED not in out
    failed = [e for e in _logged_from(out) if e["event"] == "events.handler_failed"]
    assert len(failed) == 1
    assert failed[0]["stage"] == "handle"
    assert "exception" not in failed[0]
    assert failed[0]["sqlstate"] == _SQLSTATES[failure]


# -- batch handlers ----------------------------------------------------------------------------


def _batch_recording(name: str, calls: list[list[UUID]]) -> Subscription[Any]:
    """Loads what it needs with one IN-list query, then writes all effects in one statement."""

    async def handle_many(events: Sequence[ThingRecorded], ctx: HandlerContext) -> None:
        ids = [e.event_id for e in events]
        calls.append(ids)
        await ctx.session.execute(select(effect.c.event_id).where(effect.c.event_id.in_(ids)))
        await ctx.session.execute(
            insert(effect), [{"event_id": i, "handler_name": name} for i in ids]
        )

    return subscribe_many(ThingRecorded, name, SUBSCRIBER, handle_many)


async def test_a_batch_handler_gets_all_due_events_in_one_call_within_the_query_budget(
    engine: AsyncEngine, clock: FixedClock
):
    calls: list[list[UUID]] = []
    await _publish(engine, *(_event(n) for n in range(1, 13)))
    dispatcher = _dispatcher(engine, clock, _batch_recording("sub.batch", calls))

    with query_budget() as shapes:
        report = await dispatcher.run_once()

    assert report == DispatchReport(delivered=12)
    assert calls == [[UUID(int=n) for n in range(1, 13)]]
    assert await _effects(engine) == [(UUID(int=n), "sub.batch") for n in range(1, 13)]
    assert max(shapes.values()) == 1  # every query shape ran once, however many events


def _batch_poisoned_by(poison: UUID, name: str, calls: list[list[UUID]]) -> Subscription[Any]:
    """Writes every effect, then raises whenever the batch holds `poison` (writes rolled back)."""

    async def handle_many(events: Sequence[ThingRecorded], ctx: HandlerContext) -> None:
        ids = [e.event_id for e in events]
        calls.append(ids)
        await ctx.session.execute(
            insert(effect), [{"event_id": i, "handler_name": name} for i in ids]
        )
        if poison in ids:
            raise FlakyError("batch handler broke")

    return subscribe_many(ThingRecorded, name, SUBSCRIBER, handle_many)


async def test_a_failing_event_in_a_batch_is_retried_and_dead_lettered_alone(
    engine: AsyncEngine, clock: FixedClock
):
    calls: list[list[UUID]] = []
    await _publish(engine, *(_event(n) for n in range(1, 13)))
    dispatcher = _dispatcher(engine, clock, _batch_poisoned_by(UUID(int=3), "sub.batch", calls))

    first = await dispatcher.run_once()

    assert first == DispatchReport(delivered=11, retried=1)
    assert await _effects(engine) == [(UUID(int=n), "sub.batch") for n in range(1, 13) if n != 3]
    calls.clear()
    reports: list[DispatchReport] = []
    for _ in range(4):
        clock.advance(timedelta(minutes=5))
        reports.append(await dispatcher.run_once())
    assert reports == [DispatchReport(retried=1)] * 3 + [DispatchReport(dead_lettered=1)]
    assert calls == [[UUID(int=3)]] * 4  # retried alone, never with the delivered events
    letters = await _dead_letters(engine)
    assert [
        (e.dead_event_id, e.handler_name, e.attempts)
        for e in letters
        if isinstance(e, EventDeadLettered)
    ] == [(UUID(int=3), "sub.batch", 5)]
    assert len(await _effects(engine)) == 11


async def test_a_batch_whose_events_all_fail_runs_no_repeated_dispatcher_statements(
    engine: AsyncEngine, clock: FixedClock
):
    """Only proves the dispatcher's own statements do not repeat during the per-event fallback
    (the failing handler here runs no queries of its own)."""

    async def broken(events: Sequence[ThingRecorded], ctx: HandlerContext) -> None:
        raise FlakyError("batch handler broke")

    await _publish(engine, *(_event(n) for n in range(1, 13)))
    dispatcher = _dispatcher(
        engine, clock, subscribe_many(ThingRecorded, "sub.batch", SUBSCRIBER, broken)
    )

    with query_budget():
        report = await dispatcher.run_once()

    assert report == DispatchReport(retried=3)  # nine deferred, not called


async def test_a_failing_batch_stops_retrying_events_alone_after_a_few_failures(
    engine: AsyncEngine, clock: FixedClock
):
    """One cause failing every event costs the batch call plus a bounded number of single-event
    calls, not one per event; the events not retried alone fail this pass and are due again."""
    calls: list[int] = []

    async def broken(events: Sequence[ThingRecorded], ctx: HandlerContext) -> None:
        calls.append(len(events))
        raise FlakyError("batch handler broke")

    await _publish(engine, *(_event(n) for n in range(1, 13)))
    dispatcher = _dispatcher(
        engine, clock, subscribe_many(ThingRecorded, "sub.batch", SUBSCRIBER, broken)
    )

    report = await dispatcher.run_once()

    assert report == DispatchReport(retried=3)  # the other nine were not called: still pending
    assert calls == [12, 1, 1, 1, 9]
    calls.clear()
    clock.advance(timedelta(minutes=5))
    assert await dispatcher.run_once() == DispatchReport(retried=3)  # all due again, same bound
    assert calls == [12, 1, 1, 1, 9]


async def test_good_events_behind_three_poison_events_are_delivered_and_the_poison_dies(
    engine: AsyncEngine, clock: FixedClock
):
    calls: list[list[UUID]] = []
    poison = {UUID(int=n) for n in (1, 2, 3)}

    async def handle_many(events: Sequence[ThingRecorded], ctx: HandlerContext) -> None:
        ids = [e.event_id for e in events]
        calls.append(ids)
        if poison & set(ids):
            raise FlakyError("poison")
        await ctx.session.execute(
            insert(effect), [{"event_id": i, "handler_name": "sub.batch"} for i in ids]
        )

    await _publish(engine, *(_event(n) for n in range(1, 9)))
    dispatcher = _dispatcher(
        engine, clock, subscribe_many(ThingRecorded, "sub.batch", SUBSCRIBER, handle_many)
    )

    first = await dispatcher.run_once()

    assert first == DispatchReport(delivered=5, retried=3)  # the rest batch of five succeeded
    assert [len(c) for c in calls] == [8, 1, 1, 1, 5]
    assert await _effects(engine) == [(UUID(int=n), "sub.batch") for n in range(4, 9)]
    reports: list[DispatchReport] = []
    for _ in range(4):
        clock.advance(timedelta(minutes=5))
        reports.append(await dispatcher.run_once())
    assert reports == [DispatchReport(retried=3)] * 3 + [DispatchReport(dead_lettered=3)]
    assert len(await _effects(engine)) == 5


async def test_events_deferred_by_a_failing_rest_batch_are_not_charged_an_attempt(
    engine: AsyncEngine, clock: FixedClock
):
    calls: list[list[UUID]] = []
    poison = {UUID(int=n) for n in (1, 2, 3, 4, 5, 6)}

    async def handle_many(events: Sequence[ThingRecorded], ctx: HandlerContext) -> None:
        ids = [e.event_id for e in events]
        calls.append(ids)
        if poison & set(ids):
            raise FlakyError("poison")
        await ctx.session.execute(
            insert(effect), [{"event_id": i, "handler_name": "sub.batch"} for i in ids]
        )

    await _publish(engine, *(_event(n) for n in range(1, 11)))
    dispatcher = _dispatcher(
        engine, clock, subscribe_many(ThingRecorded, "sub.batch", SUBSCRIBER, handle_many)
    )

    assert await dispatcher.run_once() == DispatchReport(retried=3)  # 1-3 charged; 4-10 deferred
    # 4-6 charged (1-3 are in backoff), then the rest batch of four (7-10) succeeds
    assert await dispatcher.run_once() == DispatchReport(delivered=4, retried=3)
    assert [len(c) for c in calls] == [10, 1, 1, 1, 7, 7, 1, 1, 1, 4]


async def _corrupt_payloads(engine: AsyncEngine, *numbers: int) -> None:
    outbox = tables_for(PUBLISHER).outbox
    async with AsyncSession(engine) as session, session.begin():
        await session.execute(
            update(outbox)
            .where(outbox.c.event_id.in_([UUID(int=n) for n in numbers]))
            .values(payload={"thing_id": "not-a-uuid"})
        )


async def test_a_batch_with_one_unloadable_payload_delivers_the_rest_in_one_call(
    engine: AsyncEngine, clock: FixedClock
):
    calls: list[list[UUID]] = []
    await _publish(engine, *(_event(n) for n in range(1, 5)))
    await _corrupt_payloads(engine, 2)
    dispatcher = _dispatcher(engine, clock, _batch_recording("sub.batch", calls))

    report = await dispatcher.run_once()

    assert report == DispatchReport(delivered=3, retried=1)
    assert calls == [[UUID(int=1), UUID(int=3), UUID(int=4)]]


async def test_a_batch_of_two_with_one_unloadable_payload_handles_the_other_once(
    engine: AsyncEngine, clock: FixedClock
):
    calls: list[list[UUID]] = []
    await _publish(engine, _event(1), _event(2))
    await _corrupt_payloads(engine, 2)
    dispatcher = _dispatcher(engine, clock, _batch_recording("sub.batch", calls))

    report = await dispatcher.run_once()

    assert report == DispatchReport(delivered=1, retried=1)
    assert calls == [[UUID(int=1)]]
    assert await _effects(engine) == [(UUID(int=1), "sub.batch")]


async def test_a_batch_whose_payloads_all_fail_to_load_never_calls_the_handler(
    engine: AsyncEngine, clock: FixedClock
):
    calls: list[list[UUID]] = []
    await _publish(engine, _event(1), _event(2), _event(3))
    await _corrupt_payloads(engine, 1, 2, 3)
    dispatcher = _dispatcher(engine, clock, _batch_recording("sub.batch", calls))

    report = await dispatcher.run_once()

    assert report == DispatchReport(retried=3)
    assert calls == []


# -- catch-up of an opted-in subscription (task 07-06) -----------------------------------------


async def test_a_catch_up_subscription_gets_events_dispatched_before_it_existed(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1), _event(2))
    await _dispatcher(engine, clock, _recording("sub.a")).run_once()
    await _publish(engine, _event(3))

    report = await _dispatcher(
        engine, clock, _recording("sub.a"), _recording("sub.b", catch_up=True)
    ).run_once()

    assert report.delivered == 4  # sub.a: event 3; sub.b: events 1, 2 and 3
    assert await _effects(engine) == [
        (UUID(int=1), "sub.a"),
        (UUID(int=1), "sub.b"),
        (UUID(int=2), "sub.a"),
        (UUID(int=2), "sub.b"),
        (UUID(int=3), "sub.a"),
        (UUID(int=3), "sub.b"),
    ]


async def test_a_subscription_without_catch_up_never_gets_events_dispatched_before_it_existed(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1), _event(2))
    await _dispatcher(engine, clock).run_once()
    await _publish(engine, _event(3))

    report = await _dispatcher(engine, clock, _recording("sub.late")).run_once()

    assert report.delivered == 1
    assert await _effects(engine) == [(UUID(int=3), "sub.late")]


async def test_a_catch_up_subscription_with_partial_history_gets_only_the_missing_events(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1), _event(2))
    await _dispatcher(engine, clock).run_once()
    await _publish(engine, _event(3))
    await _dispatcher(engine, clock, _recording("sub.late")).run_once()  # before it opted in

    report = await _dispatcher(engine, clock, _recording("sub.late", catch_up=True)).run_once()

    assert report.delivered == 2
    assert await _effects(engine) == [
        (UUID(int=1), "sub.late"),
        (UUID(int=2), "sub.late"),
        (UUID(int=3), "sub.late"),
    ]


async def test_a_caught_up_subscription_gets_no_redelivery_after_restart(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1), _event(2))
    await _dispatcher(engine, clock, _recording("sub.a", catch_up=True)).run_once()

    report = await _dispatcher(engine, clock, _recording("sub.a", catch_up=True)).run_once()

    assert report == DispatchReport()
    assert await _effects(engine) == [(UUID(int=1), "sub.a"), (UUID(int=2), "sub.a")]


async def test_catch_up_on_thousands_of_events_runs_in_outbox_order_within_the_query_budget(
    engine: AsyncEngine, clock: FixedClock
):
    seen: list[UUID] = []

    async def handle(event: DomainEvent, ctx: HandlerContext) -> None:
        seen.append(event.event_id)

    old = [_event(n) for n in range(1, 3001)]
    async with AsyncSession(engine) as session, session.begin():
        await OutboxEventPublisher(session, PUBLISHER).publish_all(old)
    while (await _dispatcher(engine, clock).run_once()).work_done:
        pass
    late = subscribe(ThingRecorded, "sub.late", SUBSCRIBER, handle, catch_up=True)
    dispatcher = _dispatcher(engine, clock, late)

    while True:
        with query_budget():
            report = await dispatcher.run_once()
        if not report.work_done:
            break

    assert seen == [e.event_id for e in old]


async def test_a_dead_delivery_stays_dead_after_restart(engine: AsyncEngine, clock: FixedClock):
    await _publish(engine, _event(1))
    first = _dispatcher(engine, clock, _failing("sub.a", 99))
    await _run_until_settled(first, clock)
    effects_before = await _effects(engine)

    restarted = _dispatcher(
        engine, clock, subscribe(ThingRecorded, "sub.a", SUBSCRIBER, _noop, catch_up=True)
    )
    report = await _run_until_settled(restarted, clock)

    assert report == DispatchReport()
    assert await _effects(engine) == effects_before == []
    assert len(await _dead_letters(engine)) == 1


async def _noop(event: DomainEvent, ctx: HandlerContext) -> None:
    await _record_effect(event, ctx, "sub.a")


class _FailsOnce:
    """A session factory whose first session raises, as a deadlock victim would."""

    def __init__(self, inner: async_sessionmaker[AsyncSession]) -> None:
        self._inner = inner
        self._failed = False

    def __call__(self) -> AsyncSession:
        if not self._failed:
            self._failed = True
            raise RuntimeError("deadlock detected")
        return self._inner()


async def test_a_failed_catch_up_is_retried_on_the_next_pass(
    engine: AsyncEngine, clock: FixedClock
):
    await _publish(engine, _event(1))
    await _dispatcher(engine, clock).run_once()
    inner = async_sessionmaker(engine, expire_on_commit=False)
    dispatcher = Dispatcher(
        _FailsOnce(inner),  # pyright: ignore[reportArgumentType]
        clock,
        SETTINGS,
        [PUBLISHER, SUBSCRIBER],
        [_recording("sub.late", catch_up=True)],
    )

    with pytest.raises(RuntimeError, match="deadlock"):
        await dispatcher.run_once()
    report = await dispatcher.run_once()

    assert report.delivered == 1
    assert await _effects(engine) == [(UUID(int=1), "sub.late")]


async def test_a_handler_whose_event_type_never_occurs_gets_no_deliveries(
    engine: AsyncEngine, clock: FixedClock
):
    async def handle(event: DomainEvent, ctx: HandlerContext) -> None:
        await _record_effect(event, ctx, "sub.other")

    await _publish(engine, _event(1), _event(2))
    await _dispatcher(engine, clock).run_once()

    dispatcher = _dispatcher(
        engine, clock, subscribe(OtherThing, "sub.other", SUBSCRIBER, handle, catch_up=True)
    )
    report = await _run_until_settled(dispatcher, clock)

    assert report == DispatchReport()
    assert await _effects(engine) == []


async def test_catch_up_does_not_scan_a_publisher_that_never_carries_its_event_types(
    engine: AsyncEngine, clock: FixedClock
):
    scanned: list[str] = []

    def spy(conn: Any, cursor: Any, statement: str, *rest: Any) -> None:
        if statement.startswith("INSERT INTO") and "SELECT" in statement:
            scanned.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", spy)
    await _dispatcher(engine, clock, _recording("sub.a", catch_up=True)).run_once()

    assert [s.split(" ")[2] for s in scanned] == [f"{PUBLISHER}.outbox_delivery"]

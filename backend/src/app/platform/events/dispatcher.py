"""The in-process dispatcher (spec 02): every committed outbox event reaches each subscribed
handler at least once, and in effect exactly once.

One `run_once()`:

0. **Catch up** (first pass per publisher; a failed one is retried next pass; a publisher that
   cannot carry an opted-in type is skipped). Each subscription built with
   `catch_up=True` gets a pending delivery for every outbox row of its event type that has none
   for it yet, in one `INSERT ... SELECT` per publisher in outbox order. It fills gaps per event,
   so a projection that subscribed late, or missed part of the history, is completed; the inbox
   and the handler's own idempotency guard against duplicates. Other subscriptions never get
   events dispatched before they existed. This relies on `outbox` and `outbox_delivery` rows
   never being purged (a test keeps every such `DELETE`/`TRUNCATE` out of the source): a purge
   would have to record what it removed and make catch-up refuse or report the gap.
1. **Expand.** New outbox rows of each publisher get one `outbox_delivery` row per current
   subscription and are marked dispatched.
2. **Collect.** Due pending deliveries (`next_attempt_at <= now`) are read per publisher.
3. **Deliver.** Per subscriber module, one transaction in its schema: the `inbox` rows are inserted
   with `ON CONFLICT DO NOTHING` (one statement), each newly inboxed handler call runs in its own
   savepoint with a `HandlerContext` bound to that transaction, and a failed call's inbox row is
   removed again. A conflict means the effect already committed: the handler is skipped and the
   delivery still counts as done (Grill Decision 9). A subscription with `handle_many` gets all
   its newly inboxed deliveries in one call in one savepoint; if that call raises, each event is
   handled alone in its own savepoint, so per-event outcomes are as for a per-event handler,
   until `BATCH_FALLBACK_FAILURES` of them have failed: the rest then get one more batch call
   and, if that fails, are deferred (not called, no attempt charged, still pending).
4. **Record.** Per publisher, one transaction marks each delivery delivered, retried after its
   backoff (counted from the failure time), or dead. The UPDATE only touches a delivery still
   `pending` with the `attempts` it was collected at, so a second dispatcher that handled the same
   delivery records nothing and counts nothing; a dead delivery writes `EventDeadLettered` to the
   same outbox in that same transaction (Grill Decision 10). A dead
   `EventDeadLettered` is only logged.

`start()` runs it in an asyncio task that waits for `wake()` (called after a commit that wrote
events) or the poll interval. Payloads are never logged; failures log the event ID, the handler
name and the exception, and `last_error_kind` stores the class name only.
"""

import asyncio
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import (
    DateTime,
    Integer,
    Text,
    Uuid,
    column,
    delete,
    exists,
    func,
    literal,
    select,
    tuple_,
    update,
    values,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.platform.events.outbox import EventTypeRegistry, OutboxEventPublisher
from app.platform.events.retry import is_dead, next_attempt_delay
from app.platform.events.tables import tables_for
from app.platform.ids import Uuid7Generator
from app.platform.settings import Settings
from app.ports.events import DomainEvent, EventDeadLettered, HandlerContext, Subscription
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock

BATCH_FALLBACK_FAILURES = 3
"""Events of a failed batch that may fail alone before the others are not retried this pass."""

log = structlog.get_logger("events")

BATCH_SIZE = 100
"""Outbox rows expanded, and due deliveries read, per publisher and run."""


@dataclass(frozen=True)
class DispatchReport:
    """What one `run_once()` did."""

    delivered: int = 0
    retried: int = 0
    dead_lettered: int = 0
    expanded: int = field(default=0, compare=False)
    """Outbox rows given their deliveries; work, but not part of the delivery outcome."""

    def __add__(self, other: DispatchReport) -> DispatchReport:
        return DispatchReport(
            self.delivered + other.delivered,
            self.retried + other.retried,
            self.dead_lettered + other.dead_lettered,
            self.expanded + other.expanded,
        )

    @property
    def work_done(self) -> bool:
        return bool(self.delivered or self.retried or self.dead_lettered or self.expanded)


@dataclass(frozen=True)
class _Due:
    publisher: str
    event_id: UUID
    handler_name: str
    attempts: int
    event_type: str
    payload: dict[str, Any]
    occurred_at: datetime


@dataclass(frozen=True)
class _Outcome:
    due: _Due
    error_kind: str | None
    """None when delivered; else the exception class name."""
    at: datetime
    """When the handler call finished: retry backoff counts from here."""
    deferred: bool = False
    """The handler was not called for this delivery: no attempt is charged and it stays pending
    as it was (due again at once). `error_kind` is still set so its inbox row is removed."""


def _may_carry(publisher: str, event_type: str) -> bool:
    """A publisher's outbox holds its own events (`<module>.Name`) and the dead letters the
    dispatcher publishes for any module."""
    return event_type.startswith(f"{publisher}.") or event_type == EventDeadLettered.event_type


class DuplicateHandlerError(ValueError):
    pass


class Dispatcher:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        clock: Clock,
        settings: Settings,
        publishers: list[str],
        subscriptions: list[Subscription[Any]],
        *,
        ids: IdGenerator | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock
        self._settings = settings
        self._publishers = list(dict.fromkeys(publishers))
        self._ids = ids or Uuid7Generator()
        self._subscriptions: dict[str, Subscription[Any]] = {}
        self._by_event_type: dict[str, list[Subscription[Any]]] = defaultdict(list)
        self._registry = EventTypeRegistry()
        self._registry.register(EventDeadLettered)
        for sub in subscriptions:
            if sub.handler_name in self._subscriptions:
                raise DuplicateHandlerError(f"handler {sub.handler_name!r} is subscribed twice")
            self._subscriptions[sub.handler_name] = sub
            self._by_event_type[sub.event_type.event_type].append(sub)
            self._registry.register(sub.event_type)
        self._caught_up: set[str] = set()
        self._lock = asyncio.Lock()
        self._woken = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    # -- background task ---------------------------------------------------------------------

    def wake(self) -> None:
        """Ask the running task for a pass now (the outbox publisher's after-commit signal)."""
        self._woken.set()

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run_forever(), name="events-dispatcher")

    async def stop(self) -> None:
        """Cancel the task. A pass cut short rolls back; the inbox makes its redelivery a no-op."""
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def _run_forever(self) -> None:
        while True:
            self._woken.clear()
            try:
                while (await self.run_once()).work_done:
                    pass
            except Exception:
                log.exception("events.dispatch_failed")
            with suppress(TimeoutError):
                await asyncio.wait_for(
                    self._woken.wait(), self._settings.events_poll_interval_seconds
                )

    # -- one pass ----------------------------------------------------------------------------

    async def run_once(self) -> DispatchReport:
        async with self._lock:
            now = self._clock.now()
            for publisher in self._publishers:
                if publisher not in self._caught_up:
                    await self._catch_up(publisher, now)
                    self._caught_up.add(publisher)
            expanded = 0
            for publisher in self._publishers:
                expanded += await self._expand(publisher, now)
            due: list[_Due] = []
            for publisher in self._publishers:
                due += await self._collect(publisher, now)
            outcomes: list[_Outcome] = []
            for module, deliveries in _group(due, lambda d: self._module_of(d)).items():
                outcomes += await self._deliver(module, deliveries, now)
            report = DispatchReport(expanded=expanded)
            for publisher, results in _group(outcomes, lambda o: o.due.publisher).items():
                report += await self._record(publisher, results, now)
            if report.work_done:
                log.info(
                    "events.dispatch",
                    delivered=report.delivered,
                    retried=report.retried,
                    dead_lettered=report.dead_lettered,
                )
            return report

    def _module_of(self, due: _Due) -> str:
        return self._subscriptions[due.handler_name].module

    async def _catch_up(self, publisher: str, now: datetime) -> None:
        """Give each `catch_up` subscription a delivery for every outbox row of its event type in
        `publisher` that has none for it: one statement, whatever the backlog. Rows not yet
        dispatched are included; `_expand` then skips them (`ON CONFLICT DO NOTHING`)."""
        opted_in = [
            sub
            for sub in self._subscriptions.values()
            if sub.catch_up and _may_carry(publisher, sub.event_type.event_type)
        ]
        if not opted_in:
            return
        tables = tables_for(publisher)
        outbox, delivery = tables.outbox, tables.outbox_delivery
        subs = values(
            column("handler_name", Text()), column("event_type", Text()), name="catch_up_sub"
        ).data([(sub.handler_name, sub.event_type.event_type) for sub in opted_in])
        missing = (
            select(
                outbox.c.event_id,
                subs.c.handler_name,
                literal("pending"),
                literal(0),
                literal(now, DateTime(timezone=True)),
            )
            .join(subs, subs.c.event_type == outbox.c.event_type)
            .where(
                ~exists().where(
                    delivery.c.event_id == outbox.c.event_id,
                    delivery.c.handler_name == subs.c.handler_name,
                )
            )
            .order_by(outbox.c.occurred_at, outbox.c.event_id, subs.c.handler_name)
        )
        async with self._session_factory() as session, session.begin():
            inserted = await session.execute(
                pg_insert(delivery)
                .from_select(
                    ["event_id", "handler_name", "status", "attempts", "next_attempt_at"], missing
                )
                .on_conflict_do_nothing()
                .returning(delivery.c.handler_name)
            )
            caught_up = Counter(inserted.scalars())
        for handler, events in sorted(caught_up.items()):
            log.info(
                "events.subscription_caught_up", publisher=publisher, handler=handler, events=events
            )

    async def _expand(self, publisher: str, now: datetime) -> int:
        """Give new outbox rows their deliveries; returns how many rows it expanded."""
        tables = tables_for(publisher)
        outbox = tables.outbox
        async with self._session_factory() as session, session.begin():
            rows = (
                await session.execute(
                    select(outbox.c.event_id, outbox.c.event_type)
                    .where(outbox.c.dispatched_at.is_(None))
                    .order_by(outbox.c.occurred_at, outbox.c.event_id)
                    .limit(BATCH_SIZE)
                    .with_for_update(skip_locked=True)
                )
            ).all()
            if not rows:
                return 0
            deliveries = [
                {
                    "event_id": row.event_id,
                    "handler_name": sub.handler_name,
                    "status": "pending",
                    "attempts": 0,
                    "next_attempt_at": now,
                }
                for row in rows
                for sub in self._by_event_type.get(row.event_type, [])
            ]
            if deliveries:
                await session.execute(
                    pg_insert(tables.outbox_delivery).values(deliveries).on_conflict_do_nothing()
                )
            await session.execute(
                update(outbox)
                .where(outbox.c.event_id.in_([row.event_id for row in rows]))
                .values(dispatched_at=now)
            )
        return len(rows)

    async def _collect(self, publisher: str, now: datetime) -> list[_Due]:
        if not self._subscriptions:
            return []
        tables = tables_for(publisher)
        outbox, delivery = tables.outbox, tables.outbox_delivery
        async with self._session_factory() as session:
            rows = (
                await session.execute(
                    select(
                        delivery.c.event_id,
                        delivery.c.handler_name,
                        delivery.c.attempts,
                        outbox.c.event_type,
                        outbox.c.payload,
                        outbox.c.occurred_at,
                    )
                    .join(outbox, outbox.c.event_id == delivery.c.event_id)
                    .where(
                        delivery.c.status == "pending",
                        delivery.c.next_attempt_at <= now,
                        delivery.c.handler_name.in_(list(self._subscriptions)),
                    )
                    .order_by(outbox.c.occurred_at, outbox.c.event_id, delivery.c.handler_name)
                    .limit(BATCH_SIZE)
                )
            ).all()
        return [
            _Due(
                publisher,
                row.event_id,
                row.handler_name,
                row.attempts,
                row.event_type,
                row.payload,
                row.occurred_at,
            )
            for row in rows
        ]

    async def _deliver(self, module: str, deliveries: list[_Due], now: datetime) -> list[_Outcome]:
        deliveries.sort(key=lambda d: (d.occurred_at, d.event_id, d.handler_name))
        inbox = tables_for(module).inbox
        outcomes: list[_Outcome] = []
        try:
            async with self._session_factory() as session, session.begin():
                inserted = await session.execute(
                    pg_insert(inbox)
                    .values(
                        [
                            {
                                "handler_name": d.handler_name,
                                "event_id": d.event_id,
                                "processed_at": now,
                            }
                            for d in deliveries
                        ]
                    )
                    .on_conflict_do_nothing()
                    .returning(inbox.c.handler_name, inbox.c.event_id)
                )
                new = {(row.handler_name, row.event_id) for row in inserted}
                # A conflict means the effect already committed: done, handler skipped.
                outcomes += [
                    _Outcome(d, None, now)
                    for d in deliveries
                    if (d.handler_name, d.event_id) not in new
                ]
                for call in self._calls(
                    d for d in deliveries if (d.handler_name, d.event_id) in new
                ):
                    outcomes += await self._handle_call(session, call)
                failed = [(o.due.handler_name, o.due.event_id) for o in outcomes if o.error_kind]
                if failed:
                    await session.execute(
                        delete(inbox).where(
                            tuple_(inbox.c.handler_name, inbox.c.event_id).in_(failed)
                        )
                    )
        except Exception as e:
            # The subscriber transaction itself failed: nothing of this batch committed.
            log.exception("events.subscriber_transaction_failed", module=module)
            failed_at = self._clock.now()
            return [_Outcome(due, type(e).__name__, failed_at) for due in deliveries]
        return outcomes

    def _calls(self, deliveries: Iterable[_Due]) -> list[list[_Due]]:
        """Handler calls in delivery order: one per delivery, except that a subscription with
        `handle_many` gets all its deliveries in one call, placed at its first delivery."""
        calls: list[list[_Due]] = []
        batches: dict[str, list[_Due]] = {}
        for due in deliveries:
            if self._subscriptions[due.handler_name].handle_many is None:
                calls.append([due])
            elif due.handler_name in batches:
                batches[due.handler_name].append(due)
            else:
                batches[due.handler_name] = [due]
                calls.append(batches[due.handler_name])
        return calls

    async def _handle_call(self, session: AsyncSession, dues: list[_Due]) -> list[_Outcome]:
        """Run one handler call. A batch of two or more goes to `handle_many` in one savepoint;
        if it raises, each event is retried alone in its own savepoint, so only the events that
        fail on their own get a failed outcome."""
        subscription = self._subscriptions[dues[0].handler_name]
        if subscription.handle_many is None or len(dues) == 1:
            return [await self._handle(session, due) for due in dues]
        outcomes: list[_Outcome] = []
        loaded: list[tuple[_Due, DomainEvent]] = []
        for due in dues:
            try:
                loaded.append((due, self._registry.load(due.event_type, due.payload)))
            except Exception as e:
                outcomes.append(self._failed(due, "load", e))
        if len(loaded) < 2:
            # Nothing to batch: no handler call at all, or the one event through the per-event path.
            return outcomes + [await self._handle(session, due, event) for due, event in loaded]
        try:
            async with session.begin_nested():
                await subscription.handle_many(
                    [event for _, event in loaded], HandlerContext(session, self._clock)
                )
        except Exception as e:
            log.exception(
                "events.batch_handler_failed",
                handler=subscription.handler_name,
                events=len(loaded),
                error=type(e).__name__,
            )
            error_kind = type(e).__name__
            return outcomes + await self._retry_alone(session, loaded, error_kind)
        at = self._clock.now()
        return outcomes + [_Outcome(due, None, at) for due, _ in loaded]

    async def _retry_alone(
        self, session: AsyncSession, loaded: list[tuple[_Due, DomainEvent]], batch_error: str
    ) -> list[_Outcome]:
        """After a failed batch, handle each event alone so a poison event does not hold back the
        rest. Bounded: once `BATCH_FALLBACK_FAILURES` events have failed alone, the cause is
        taken to hit many events. The others get one more batch call without the failed ones; if
        that fails too they are deferred (not called, no attempt charged, still pending) and the
        next pass reaches them while the failed ones are in backoff. One cause costs a bounded
        number of handler calls per pass, and no event is dead-lettered unhandled."""
        outcomes: list[_Outcome] = []
        failures = 0
        for position, (due, event) in enumerate(loaded):
            if failures >= BATCH_FALLBACK_FAILURES:
                outcomes += await self._retry_rest(session, loaded[position:], batch_error)
                break
            outcome = await self._handle(session, due, event)
            failures += outcome.error_kind is not None
            outcomes.append(outcome)
        return outcomes

    async def _retry_rest(
        self, session: AsyncSession, rest: list[tuple[_Due, DomainEvent]], batch_error: str
    ) -> list[_Outcome]:
        if len(rest) == 1:
            return [await self._handle(session, rest[0][0], rest[0][1])]
        subscription = self._subscriptions[rest[0][0].handler_name]
        handle_many = subscription.handle_many
        if handle_many is None:  # pragma: no cover - only batch subscriptions get here
            raise RuntimeError("a fallback batch needs a batch handler")
        try:
            async with session.begin_nested():
                await handle_many(
                    [event for _, event in rest], HandlerContext(session, self._clock)
                )
        except Exception:
            log.warning(
                "events.batch_fallback_deferred",
                handler=subscription.handler_name,
                events=len(rest),
                error=batch_error,
            )
            at = self._clock.now()
            return [_Outcome(d, batch_error, at, deferred=True) for d, _ in rest]
        at = self._clock.now()
        return [_Outcome(d, None, at) for d, _ in rest]

    async def _handle(
        self, session: AsyncSession, due: _Due, event: DomainEvent | None = None
    ) -> _Outcome:
        subscription = self._subscriptions[due.handler_name]
        # `stage` tells a payload that failed to load apart from a failing handler: the
        # log processor drops the traceback of validation and driver errors (values).
        stage = "load"
        try:
            if event is None:
                event = self._registry.load(due.event_type, due.payload)
            stage = "handle"
            async with session.begin_nested():
                await subscription.handle(event, HandlerContext(session, self._clock))
        except Exception as e:
            return self._failed(due, stage, e)
        return _Outcome(due, None, self._clock.now())

    def _failed(self, due: _Due, stage: str, e: Exception) -> _Outcome:
        """Log a failed delivery (call from an `except` block) and return its outcome."""
        log.exception(
            "events.handler_failed",
            event_id=str(due.event_id),
            handler=due.handler_name,
            attempt=due.attempts + 1,
            stage=stage,
            error=type(e).__name__,
        )
        return _Outcome(due, type(e).__name__, self._clock.now())

    async def _record(
        self, publisher: str, outcomes: list[_Outcome], now: datetime
    ) -> DispatchReport:
        settings = self._settings
        # Keyed by delivery: `_collect` returns unique keys, so one outcome each per pass.
        planned: dict[tuple[UUID, str], tuple[_Outcome, str, datetime]] = {}
        for outcome in outcomes:
            if outcome.deferred:
                continue  # not called: stays pending as it was
            due, attempts = outcome.due, outcome.due.attempts + 1
            next_attempt_at = now
            if outcome.error_kind is None:
                status = "delivered"
            elif is_dead(attempts, settings.events_max_attempts):
                status = "dead"
            else:
                status = "pending"
                next_attempt_at = outcome.at + next_attempt_delay(
                    attempts,
                    settings.events_backoff_base_seconds,
                    settings.events_backoff_cap_seconds,
                )
            planned[(due.event_id, due.handler_name)] = (outcome, status, next_attempt_at)
        if not planned:
            return DispatchReport()
        rows = values(
            column("event_id", Uuid()),
            column("handler_name", Text()),
            column("status", Text()),
            column("attempts", Integer()),
            column("old_attempts", Integer()),
            column("next_attempt_at", DateTime(timezone=True)),
            column("error_kind", Text()),
            name="outcome",
        ).data(
            [
                (
                    o.due.event_id,
                    o.due.handler_name,
                    status,
                    o.due.attempts + 1,
                    o.due.attempts,
                    next_attempt_at,
                    o.error_kind,
                )
                for o, status, next_attempt_at in planned.values()
            ]
        )
        delivery = tables_for(publisher).outbox_delivery
        report = DispatchReport()
        async with self._session_factory() as session, session.begin():
            # Guarded: only a delivery still pending at the attempts it was collected with is
            # updated, so a concurrent dispatcher's outcome for it is dropped, not repeated.
            applied = await session.execute(
                update(delivery)
                .where(
                    delivery.c.event_id == rows.c.event_id,
                    delivery.c.handler_name == rows.c.handler_name,
                    delivery.c.status == "pending",
                    delivery.c.attempts == rows.c.old_attempts,
                )
                .values(
                    status=rows.c.status,
                    attempts=rows.c.attempts,
                    next_attempt_at=rows.c.next_attempt_at,
                    last_error_kind=func.coalesce(rows.c.error_kind, delivery.c.last_error_kind),
                )
                .returning(delivery.c.event_id, delivery.c.handler_name)
            )
            dead: list[_Due] = []
            for row in applied:
                outcome, status, _ = planned[(row.event_id, row.handler_name)]
                if status == "delivered":
                    report += DispatchReport(delivered=1)
                elif status == "dead":
                    report += DispatchReport(dead_lettered=1)
                    dead.append(outcome.due)
                else:
                    report += DispatchReport(retried=1)
            await OutboxEventPublisher(session, publisher, on_commit=self.wake).publish_all(
                self._dead_letters(publisher, dead, now)
            )
        return report

    def _dead_letters(
        self, publisher: str, dead: Iterable[_Due], now: datetime
    ) -> list[EventDeadLettered]:
        letters: list[EventDeadLettered] = []
        for due in dead:
            attempts = due.attempts + 1
            if due.event_type == EventDeadLettered.event_type:
                # Never re-published, so a failing dead-letter handler cannot loop.
                log.error(
                    "events.dead_letter_dropped",
                    event_id=str(due.event_id),
                    handler=due.handler_name,
                    attempts=attempts,
                )
                continue
            log.warning(
                "events.dead_lettered",
                event_id=str(due.event_id),
                handler=due.handler_name,
                attempts=attempts,
            )
            letters.append(
                EventDeadLettered(
                    event_id=self._ids.new_id(),
                    occurred_at=now,
                    publisher_module=publisher,
                    dead_event_type=due.event_type,
                    dead_event_id=due.event_id,
                    handler_name=due.handler_name,
                    attempts=attempts,
                )
            )
        return letters


def _group[T](items: Sequence[T], key: Callable[[T], str]) -> dict[str, list[T]]:
    groups: dict[str, list[T]] = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return groups

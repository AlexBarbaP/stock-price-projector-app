"""The in-process dispatcher (spec 02): every committed outbox event reaches each subscribed
handler at least once, and in effect exactly once.

One `run_once()`:

1. **Expand.** New outbox rows of each publisher get one `outbox_delivery` row per current
   subscription and are marked dispatched.
2. **Collect.** Due pending deliveries (`next_attempt_at <= now`) are read per publisher.
3. **Deliver.** Per subscriber module, one transaction in its schema: the `inbox` rows are inserted
   with `ON CONFLICT DO NOTHING` (one statement), each newly inboxed handler call runs in its own
   savepoint with a `HandlerContext` bound to that transaction, and a failed call's inbox row is
   removed again. A conflict means the effect already committed: the handler is skipped and the
   delivery still counts as done (Grill Decision 9).
4. **Record.** Per publisher, one transaction marks each delivery delivered, retried after its
   backoff, or dead; a dead delivery writes `EventDeadLettered` to the same outbox in that same
   transaction (Grill Decision 10). A dead `EventDeadLettered` is only logged.

`start()` runs it in an asyncio task that waits for `wake()` (called after a commit that wrote
events) or the poll interval. Payloads are never logged; failures log the event ID, the handler
name and the exception, and `last_error_kind` stores the class name only.
"""

import asyncio
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

import structlog
from pydantic import ValidationError
from sqlalchemy import Text, bindparam, delete, func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.platform.events.outbox import EventTypeRegistry, OutboxEventPublisher
from app.platform.events.retry import is_dead, next_attempt_delay
from app.platform.events.tables import tables_for
from app.platform.ids import Uuid7Generator
from app.platform.settings import Settings
from app.ports.events import EventDeadLettered, HandlerContext, Subscription
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock

log = structlog.get_logger("events")

BATCH_SIZE = 100
"""Outbox rows expanded, and due deliveries read, per publisher and run."""


@dataclass(frozen=True)
class DispatchReport:
    """What one `run_once()` did."""

    delivered: int = 0
    retried: int = 0
    dead_lettered: int = 0

    def __add__(self, other: DispatchReport) -> DispatchReport:
        return DispatchReport(
            self.delivered + other.delivered,
            self.retried + other.retried,
            self.dead_lettered + other.dead_lettered,
        )

    @property
    def work_done(self) -> bool:
        return bool(self.delivered or self.retried or self.dead_lettered)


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


class DuplicateHandlerError(ValueError):
    pass


class Dispatcher:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        clock: Clock,
        settings: Settings,
        publishers: list[str],
        subscriptions: list[Subscription],
        *,
        ids: IdGenerator | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock
        self._settings = settings
        self._publishers = list(dict.fromkeys(publishers))
        self._ids = ids or Uuid7Generator()
        self._subscriptions: dict[str, Subscription] = {}
        self._by_event_type: dict[str, list[Subscription]] = defaultdict(list)
        self._registry = EventTypeRegistry()
        self._registry.register(EventDeadLettered)
        for sub in subscriptions:
            if sub.handler_name in self._subscriptions:
                raise DuplicateHandlerError(f"handler {sub.handler_name!r} is subscribed twice")
            self._subscriptions[sub.handler_name] = sub
            self._by_event_type[sub.event_type.event_type].append(sub)
            self._registry.register(sub.event_type)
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
                await self._expand(publisher, now)
            due: list[_Due] = []
            for publisher in self._publishers:
                due += await self._collect(publisher, now)
            outcomes: list[_Outcome] = []
            for module, deliveries in _group(due, lambda d: self._module_of(d)).items():
                outcomes += await self._deliver(module, deliveries, now)
            report = DispatchReport()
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

    async def _expand(self, publisher: str, now: datetime) -> None:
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
                return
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
                for due in deliveries:
                    if (due.handler_name, due.event_id) in new:
                        outcomes.append(_Outcome(due, await self._handle(session, due)))
                    else:
                        outcomes.append(_Outcome(due, None))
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
            return [_Outcome(due, type(e).__name__) for due in deliveries]
        return outcomes

    async def _handle(self, session: AsyncSession, due: _Due) -> str | None:
        subscription = self._subscriptions[due.handler_name]
        try:
            event = self._registry.load(due.event_type, due.payload)
            async with session.begin_nested():
                await subscription.handle(event, HandlerContext(session, self._clock))
        except ValidationError as e:
            # `str(e)` and the traceback carry `input_value`: log the field locations only.
            log.error(
                "events.handler_failed",
                event_id=str(due.event_id),
                handler=due.handler_name,
                attempt=due.attempts + 1,
                error=type(e).__name__,
                error_locations=[".".join(str(p) for p in err["loc"]) for err in e.errors()],
            )
            return type(e).__name__
        except Exception as e:
            log.exception(
                "events.handler_failed",
                event_id=str(due.event_id),
                handler=due.handler_name,
                attempt=due.attempts + 1,
                error=type(e).__name__,
            )
            return type(e).__name__
        return None

    async def _record(
        self, publisher: str, outcomes: list[_Outcome], now: datetime
    ) -> DispatchReport:
        settings = self._settings
        params: list[dict[str, Any]] = []
        dead: list[_Due] = []
        report = DispatchReport()
        for outcome in outcomes:
            due, attempts = outcome.due, outcome.due.attempts + 1
            next_attempt_at = now
            if outcome.error_kind is None:
                status, report = "delivered", report + DispatchReport(delivered=1)
            elif is_dead(attempts, settings.events_max_attempts):
                status, report = "dead", report + DispatchReport(dead_lettered=1)
                dead.append(due)
            else:
                status, report = "pending", report + DispatchReport(retried=1)
                next_attempt_at = now + next_attempt_delay(
                    attempts,
                    settings.events_backoff_base_seconds,
                    settings.events_backoff_cap_seconds,
                )
            params.append(
                {
                    "k_event_id": due.event_id,
                    "k_handler_name": due.handler_name,
                    "v_status": status,
                    "v_attempts": attempts,
                    "v_next_attempt_at": next_attempt_at,
                    "v_error_kind": outcome.error_kind,
                }
            )
        delivery = tables_for(publisher).outbox_delivery
        async with self._session_factory() as session, session.begin():
            await session.execute(
                update(delivery)
                .where(
                    delivery.c.event_id == bindparam("k_event_id"),
                    delivery.c.handler_name == bindparam("k_handler_name"),
                )
                .values(
                    status=bindparam("v_status"),
                    attempts=bindparam("v_attempts"),
                    next_attempt_at=bindparam("v_next_attempt_at"),
                    last_error_kind=func.coalesce(
                        bindparam("v_error_kind", type_=Text()), delivery.c.last_error_kind
                    ),
                ),
                params,
            )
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

"""The outbox publisher and the event-type registry.

`OutboxEventPublisher` is bound to one module's schema and to the caller's transaction: the event
row is inserted in that transaction, so it commits or rolls back with the aggregate change.
Payloads are never logged.
"""

from collections.abc import Callable, Sequence
from typing import Any

import structlog
from sqlalchemy import event as sa_event
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.platform.events.tables import tables_for
from app.ports.events import DomainEvent

log = structlog.get_logger("events")


class DuplicateEventTypeError(ValueError):
    pass


class UnknownEventTypeError(LookupError):
    pass


class EventTypeRegistry:
    """Maps stored `event_type` names back to their classes. Refuses a name registered twice."""

    def __init__(self) -> None:
        self._classes: dict[str, type[DomainEvent]] = {}

    def register(self, event_class: type[DomainEvent]) -> None:
        name = getattr(event_class, "event_type", None)
        if not isinstance(name, str) or not name:
            raise ValueError(f"{event_class.__name__} has no event_type")
        known = self._classes.get(name)
        if known is not None and known is not event_class:
            raise DuplicateEventTypeError(
                f"event_type {name!r} is already registered by {known.__name__}"
            )
        self._classes[name] = event_class

    def load(self, event_type: str, payload: dict[str, Any]) -> DomainEvent:
        """Rebuild a stored event from its outbox `event_type` and JSON payload."""
        try:
            event_class = self._classes[event_type]
        except KeyError:
            raise UnknownEventTypeError(event_type) from None
        return event_class.model_validate(payload)


def _no_wake_up() -> None:
    return None


# Keys in `Session.info`: the wake-up callbacks owed by the open transaction, and a marker that
# the commit/rollback listeners are installed on that session.
_PENDING = "outbox_wake_ups"
_LISTENING = "outbox_listening"


def _fire_wake_ups(session: Session) -> None:
    # SQLAlchemy also dispatches `after_commit` when a savepoint is released; the events are
    # committed only when the outermost transaction is.
    if session.in_nested_transaction():
        return
    for wake_up in session.info.pop(_PENDING, []):
        try:
            wake_up()
        except Exception:
            # The events are committed; the dispatcher's poll still delivers them.
            log.exception("outbox wake-up failed")


def _drop_wake_ups(session: Session) -> None:
    # A savepoint rollback leaves the outer transaction, and the events written before it, alive.
    if session.in_nested_transaction():
        return
    session.info.pop(_PENDING, None)


def _owe_wake_up(session: Session, wake_up: Callable[[], None]) -> None:
    if not session.info.get(_LISTENING):
        sa_event.listen(session, "after_commit", _fire_wake_ups)
        sa_event.listen(session, "after_rollback", _drop_wake_ups)
        session.info[_LISTENING] = True
    pending: list[Callable[[], None]] = session.info.setdefault(_PENDING, [])
    if wake_up not in pending:
        pending.append(wake_up)


class OutboxEventPublisher:
    """`EventPublisher` writing to `<schema>.outbox` in the session's current transaction.

    After a commit that wrote events, `on_commit` is called once (the dispatcher's wake-up
    signal); a rollback drops it. The default is a no-op.
    """

    def __init__(
        self,
        session: AsyncSession,
        schema: str,
        on_commit: Callable[[], None] = _no_wake_up,
    ) -> None:
        self._session = session
        self._outbox = tables_for(schema).outbox
        self._on_commit = on_commit

    async def publish(self, event: DomainEvent) -> None:
        await self.publish_all([event])

    async def publish_all(self, events: Sequence[DomainEvent]) -> None:
        """Record several events with one statement (the dispatcher's dead letters)."""
        if not events:
            return
        _owe_wake_up(self._session.sync_session, self._on_commit)
        await self._session.execute(insert(self._outbox).values([_row(e) for e in events]))


def _row(event: DomainEvent) -> dict[str, Any]:
    return {
        "event_id": event.event_id,
        "event_type": type(event).event_type,
        "payload": event.model_dump(mode="json"),
        "occurred_at": event.occurred_at,
    }

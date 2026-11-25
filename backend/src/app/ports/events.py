"""Domain event ports (spec 02). Adapters live in `app.platform.events`.

Application-level, not the shared kernel: use cases publish through `EventPublisher`, and
concrete event classes live in each publisher's `application/api.py`. Payloads hold IDs and
enums, never secrets or financial values, and are never logged.
"""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar, Protocol
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.clock import Clock


class DomainEvent(BaseModel):
    """Base of every domain event. Subclasses set a stable `event_type` ("<module>.<Name>")."""

    model_config = ConfigDict(frozen=True)

    event_type: ClassVar[str]
    event_id: UUID
    occurred_at: AwareDatetime

    def __init_subclass__(cls, *, abstract: bool = False, **kwargs: Any) -> None:
        """Accept the `abstract` class keyword; `__pydantic_init_subclass__` acts on it."""
        super().__init_subclass__(**kwargs)

    @classmethod
    def __pydantic_init_subclass__(cls, *, abstract: bool = False, **kwargs: Any) -> None:
        """Fail at import, not at publish: each concrete event class names its own `event_type`.

        A shared base opts out with `class Base(DomainEvent, abstract=True)`; its subclasses
        do not inherit the opt-out.
        """
        super().__pydantic_init_subclass__(**kwargs)
        if abstract:
            return
        name = cls.__dict__.get("event_type")
        if not isinstance(name, str) or not name:
            raise TypeError(f"{cls.__name__} must define its own non-empty event_type")


class EventPublisher(Protocol):
    async def publish(self, event: DomainEvent) -> None:
        """Record `event` in the current transaction: it commits or rolls back with the change."""
        ...

    async def publish_all(self, events: Sequence[DomainEvent]) -> None:
        """Record several events in order with one statement (a use case's per-Symbol events)."""
        ...


@dataclass(frozen=True)
class HandlerContext:
    """What a handler gets: the subscriber's transaction (to build repositories) and the Clock.

    Adapter-facing: `session` is for the subscribing module's own outbound adapters (its
    repositories), never for domain or application code to query directly.

    Handlers never commit or roll back: the dispatcher owns the transaction. It runs each call in
    a savepoint, so a handler that raises loses only its own writes and the inbox row.
    """

    session: AsyncSession
    clock: Clock


@dataclass(frozen=True)
class Subscription[E: DomainEvent]:
    """A handler for one event type. Collections hold `Subscription[Any]`. Build one with
    `subscribe`, which makes the type checker verify that the handler's event parameter
    matches `event_type` (the bare constructor in a `list[Subscription[Any]]` does not)."""

    event_type: type[E]
    handler_name: str
    """Unique, "<module>.<name>"."""
    module: str
    """The subscribing module, whose schema holds the inbox."""
    handle: Callable[[E, HandlerContext], Awaitable[None]]
    handle_many: Callable[[Sequence[E], HandlerContext], Awaitable[None]] | None = None
    """Optional batch handler: all of a pass's due events for this subscription in one call, so
    it can load what it needs with one IN-list query. All or nothing: if it raises, its writes
    roll back and the dispatcher retries each event alone through `handle`, so per-event
    outcomes stay as for a per-event handler."""
    catch_up: bool = False
    """Opt in to catch-up: on each dispatcher's first pass, every outbox event of `event_type`
    without a delivery for this handler gets one, so the handler also sees events dispatched
    before it existed or while it was missing. For handlers that rebuild state (projections) and
    are safe in any order; alerts leave it off so old events are never replayed."""


def subscribe[E: DomainEvent](
    event_type: type[E],
    handler_name: str,
    module: str,
    handle: Callable[[E, HandlerContext], Awaitable[None]],
    *,
    catch_up: bool = False,
) -> Subscription[Any]:
    """Build a `Subscription`, checking `handle` against `event_type` (a handler taking a
    wider event type, such as `DomainEvent`, is accepted)."""
    return Subscription(event_type, handler_name, module, handle, catch_up=catch_up)


def subscribe_many[E: DomainEvent](
    event_type: type[E],
    handler_name: str,
    module: str,
    handle_many: Callable[[Sequence[E], HandlerContext], Awaitable[None]],
    *,
    catch_up: bool = False,
) -> Subscription[Any]:
    """Build a batch `Subscription`, checking `handle_many` against `event_type`. Its per-event
    `handle` (the fallback after a failed batch call) calls `handle_many` with one event."""

    async def handle(event: E, ctx: HandlerContext) -> None:
        await handle_many([event], ctx)

    return Subscription(event_type, handler_name, module, handle, handle_many, catch_up)


class EventDeadLettered(DomainEvent):
    """A delivery failed its last attempt. Raised by the dispatcher in the publisher's outbox."""

    event_type: ClassVar[str] = "events.EventDeadLettered"
    publisher_module: str
    dead_event_type: str
    dead_event_id: UUID
    handler_name: str
    attempts: int

"""Domain event ports (spec 02). Adapters live in `app.platform.events`.

Application-level, not the shared kernel: use cases publish through `EventPublisher`, and
concrete event classes live in each publisher's `application/api.py`. Payloads hold IDs and
enums, never secrets or financial values, and are never logged.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.clock import Clock


class DomainEvent(BaseModel):
    """Base of every domain event. Subclasses set a stable `event_type` ("<module>.<Name>")."""

    model_config = ConfigDict(frozen=True)

    event_type: ClassVar[str]
    event_id: UUID
    occurred_at: datetime

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        """Fail at import, not at publish: each event class names its own `event_type`."""
        super().__pydantic_init_subclass__(**kwargs)
        name = cls.__dict__.get("event_type")
        if not isinstance(name, str) or not name:
            raise TypeError(f"{cls.__name__} must define its own non-empty event_type")


class EventPublisher(Protocol):
    async def publish(self, event: DomainEvent) -> None:
        """Record `event` in the current transaction: it commits or rolls back with the change."""
        ...


@dataclass(frozen=True)
class HandlerContext:
    """What a handler gets: the subscriber's transaction (to build repositories) and the Clock."""

    session: AsyncSession
    clock: Clock


@dataclass(frozen=True)
class Subscription:
    event_type: type[DomainEvent]
    handler_name: str
    """Unique, "<module>.<name>"."""
    module: str
    """The subscribing module, whose schema holds the inbox."""
    handle: Callable[[DomainEvent, HandlerContext], Awaitable[None]]


class EventDeadLettered(DomainEvent):
    """A delivery failed its last attempt. Raised by the dispatcher in the publisher's outbox."""

    event_type: ClassVar[str] = "events.EventDeadLettered"
    publisher_module: str
    dead_event_type: str
    dead_event_id: UUID
    handler_name: str
    attempts: int

# pyright: reportUnnecessaryTypeIgnoreComment=error
"""`subscribe` ties a handler's event parameter to `event_type`; pyright enforces it.

The mismatched calls below (`subscribe` and `subscribe_many`) must stay type errors.
`reportUnnecessaryTypeIgnoreComment` turns their ignores into errors if pyright ever stops
detecting a mismatch.
"""

from collections.abc import Sequence
from uuid import UUID

from app.ports.events import (
    DomainEvent,
    EventDeadLettered,
    HandlerContext,
    subscribe,
    subscribe_many,
)


class _Other(DomainEvent):
    event_type = "typing_test.Other"
    thing_id: UUID


async def _on_dead_letter(event: EventDeadLettered, ctx: HandlerContext) -> None:
    return None


async def _on_any(event: DomainEvent, ctx: HandlerContext) -> None:
    return None


def test_matching_and_wider_handlers_build_a_subscription():
    assert subscribe(EventDeadLettered, "t.a", "t", _on_dead_letter).handler_name == "t.a"
    assert subscribe(_Other, "t.b", "t", _on_any).event_type is _Other


def test_a_mismatched_handler_is_a_type_error():
    # Deliberate mismatch: the handler wants EventDeadLettered, the subscription is for _Other.
    subscribe(_Other, "t.c", "t", _on_dead_letter)  # pyright: ignore[reportArgumentType]


async def _on_dead_letters(events: Sequence[EventDeadLettered], ctx: HandlerContext) -> None:
    return None


async def _on_many(events: Sequence[DomainEvent], ctx: HandlerContext) -> None:
    return None


def test_matching_and_wider_batch_handlers_build_a_subscription():
    batch = subscribe_many(EventDeadLettered, "t.d", "t", _on_dead_letters)
    assert batch.handle_many is _on_dead_letters
    assert subscribe_many(_Other, "t.e", "t", _on_many).event_type is _Other


def test_a_mismatched_batch_handler_is_a_type_error():
    # Deliberate mismatch: the handler wants EventDeadLettered, the subscription is for _Other.
    subscribe_many(_Other, "t.f", "t", _on_dead_letters)  # pyright: ignore[reportArgumentType]

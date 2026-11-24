# pyright: reportUnnecessaryTypeIgnoreComment=error
"""`subscribe` ties a handler's event parameter to `event_type`; pyright enforces it.

The mismatched call below must stay a type error. `reportUnnecessaryTypeIgnoreComment` turns
its ignore into an error if pyright ever stops detecting the mismatch.
"""

from uuid import UUID

from app.ports.events import DomainEvent, EventDeadLettered, HandlerContext, subscribe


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

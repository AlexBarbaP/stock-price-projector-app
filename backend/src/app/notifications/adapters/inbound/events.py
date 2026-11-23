"""Event subscriptions of the notifications module, collected by `app.platform.app_factory`.

Handlers run in the dispatcher's transaction on the `notifications` schema and never commit or
roll back the `HandlerContext` session. Titles and messages are never logged.
"""

from app.notifications.adapters.outbound.notifications import SqlNotificationRepository
from app.notifications.application.commands.raise_notification import RaiseNotification
from app.notifications.domain.notification import NotificationKind, Severity
from app.platform.ids import Uuid7Generator
from app.ports.events import DomainEvent, EventDeadLettered, HandlerContext, Subscription

DEAD_LETTER_TITLE = "Background task failed after retries"
_ids = Uuid7Generator()


def short_reference(event_id: object) -> str:
    """The first eight hex digits of an ID: enough to find it in the logs."""
    return str(event_id).replace("-", "")[:8]


async def _on_event_dead_lettered(event: DomainEvent, ctx: HandlerContext) -> None:
    if not isinstance(event, EventDeadLettered):
        raise TypeError(f"Expected EventDeadLettered, got {type(event).__name__}")
    message = (
        f"A handler of {event.dead_event_type} from the {event.publisher_module} module "
        f"failed after {event.attempts} attempts. Reference {short_reference(event.dead_event_id)}."
    )
    raise_notification = RaiseNotification(SqlNotificationRepository(ctx.session), ctx.clock, _ids)
    await raise_notification(
        NotificationKind.EVENT_DEAD_LETTERED,
        Severity.ERROR,
        DEAD_LETTER_TITLE,
        message,
        source_event_id=event.event_id,
    )


def subscriptions() -> list[Subscription]:
    return [
        Subscription(
            EventDeadLettered,
            "notifications.raise_on_dead_letter",
            "notifications",
            _on_event_dead_lettered,
        )
    ]

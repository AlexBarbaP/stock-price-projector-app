"""Event subscriptions of the notifications module, collected by `app.platform.app_factory`.

Handlers run in the dispatcher's transaction on the `notifications` schema and never commit or
roll back the `HandlerContext` session. Titles and messages are never logged.
"""

from collections.abc import Mapping
from datetime import UTC
from typing import Any
from uuid import UUID

from app.marketdata.application.api import (
    MarketdataApi,
    PriceUpdateFailed,
    ProviderUnavailable,
    SymbolSummary,
)
from app.notifications.adapters.outbound.notifications import SqlNotificationRepository
from app.notifications.application.commands.raise_notification import RaiseNotification
from app.notifications.domain.notification import (
    LinkScreen,
    NotificationKind,
    NotificationLink,
    Severity,
)
from app.platform.ids import Uuid7Generator
from app.ports.events import EventDeadLettered, HandlerContext, Subscription, subscribe
from app.shared_kernel.symbol_id import SymbolId

DEAD_LETTER_TITLE = "Background task failed after retries"
PRICE_UPDATE_FAILED_TITLE = "Price update failed — using stored data"
PROVIDER_UNAVAILABLE_TITLE = "Market data unavailable"
MAX_NAMED_SYMBOLS = 5
_ids = Uuid7Generator()

_FAILURE_REASONS = {
    "provider_unavailable": "The market data provider could not be reached.",
    "provider_error": "The market data provider returned an error.",
}
_UNAVAILABLE_REASONS = {
    "circuit_open": "The market data provider keeps failing, so calls are paused.",
    "budget_exhausted": "The daily request budget for market data is used up.",
}


def short_reference(event_id: UUID) -> str:
    """The first eight hex digits of an ID: enough to find it in the logs."""
    return str(event_id).replace("-", "")[:8]


def _raise(ctx: HandlerContext) -> RaiseNotification:
    return RaiseNotification(SqlNotificationRepository(ctx.session), ctx.clock, _ids)


async def _on_event_dead_lettered(event: EventDeadLettered, ctx: HandlerContext) -> None:
    message = (
        f"A handler of {event.dead_event_type} from the {event.publisher_module} module "
        f"failed after {event.attempts} attempts. Reference {short_reference(event.dead_event_id)}."
    )
    await _raise(ctx)(
        NotificationKind.EVENT_DEAD_LETTERED,
        Severity.ERROR,
        DEAD_LETTER_TITLE,
        message,
        source_event_id=event.event_id,
    )


def _named(symbol_ids: list[UUID], summaries: Mapping[SymbolId, SymbolSummary]) -> str:
    names = [s.name for i in symbol_ids if (s := summaries.get(SymbolId(i))) is not None]
    if not names:
        return f"{len(symbol_ids)} Symbol(s)"
    shown = ", ".join(names[:MAX_NAMED_SYMBOLS])
    extra = len(names) - MAX_NAMED_SYMBOLS
    return shown if extra <= 0 else f"{shown} and {extra} more"


def _failure_link(symbol_ids: list[UUID]) -> NotificationLink:
    if len(symbol_ids) == 1:
        return NotificationLink(LinkScreen.SYMBOL, str(symbol_ids[0]))
    return NotificationLink(LinkScreen.SYMBOLS)


def subscriptions(marketdata: MarketdataApi) -> list[Subscription[Any]]:
    async def on_price_update_failed(event: PriceUpdateFailed, ctx: HandlerContext) -> None:
        summaries = await marketdata.symbol_summaries([SymbolId(i) for i in event.symbol_ids])
        reason = _FAILURE_REASONS.get(event.reason, "The prices could not be updated.")
        message = f"{reason} Symbols: {_named(event.symbol_ids, summaries)}."
        if event.data_as_of is not None:
            message += f" The stored data is dated {event.data_as_of.isoformat()}."
        await _raise(ctx)(
            NotificationKind.PRICE_UPDATE_FAILED,
            Severity.WARNING,
            PRICE_UPDATE_FAILED_TITLE,
            message,
            link=_failure_link(event.symbol_ids),
            source_event_id=event.event_id,
        )

    async def on_provider_unavailable(event: ProviderUnavailable, ctx: HandlerContext) -> None:
        reason = _UNAVAILABLE_REASONS.get(event.reason, "The market data provider is unavailable.")
        if event.until is None:
            retry = "It will be retried later."
        else:
            retry = f"It will be retried after {event.until.astimezone(UTC):%Y-%m-%d %H:%M} UTC."
        await _raise(ctx)(
            NotificationKind.PROVIDER_UNAVAILABLE,
            Severity.WARNING,
            PROVIDER_UNAVAILABLE_TITLE,
            f"{reason} {retry}",
            source_event_id=event.event_id,
        )

    return [
        subscribe(
            EventDeadLettered,
            "notifications.raise_on_dead_letter",
            "notifications",
            _on_event_dead_lettered,
        ),
        subscribe(
            PriceUpdateFailed,
            "notifications.raise_on_price_update_failed",
            "notifications",
            on_price_update_failed,
        ),
        subscribe(
            ProviderUnavailable,
            "notifications.raise_on_provider_unavailable",
            "notifications",
            on_provider_unavailable,
        ),
    ]

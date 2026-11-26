"""Event subscriptions of the notifications module, collected by `app.platform.app_factory`.

Handlers run in the dispatcher's transaction on the `notifications` schema and never commit or
roll back the `HandlerContext` session. Titles and messages are never logged.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from app.marketdata.application.api import (
    FailureReason,
    MarketdataApi,
    PriceUpdateFailed,
    ProviderUnavailable,
    SymbolSummary,
    UnavailableReason,
)
from app.notifications.adapters.outbound.notifications import SqlNotificationRepository
from app.notifications.application.commands.raise_notification import (
    NotificationRequest,
    RaiseNotification,
)
from app.notifications.domain.notification import (
    LinkScreen,
    NotificationKind,
    NotificationLink,
    Severity,
)
from app.platform.ids import Uuid7Generator
from app.ports.events import (
    EventDeadLettered,
    HandlerContext,
    Subscription,
    subscribe,
    subscribe_many,
)
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.api import ValuationLabel, ValuationLabelChanged

DEAD_LETTER_TITLE = "Background task failed after retries"
PRICE_UPDATE_FAILED_TITLE = "Price update failed — using stored data"
PROVIDER_UNAVAILABLE_TITLE = "Market data unavailable"
LABEL_CHANGED_TITLE = "Valuation label changed"
REMOVED_SYMBOL = "A removed Symbol"
MAX_NAMED_SYMBOLS = 5
_ids = Uuid7Generator()

_FAILURE_REASONS = {
    FailureReason.PROVIDER_UNAVAILABLE: "The market data provider could not be reached.",
    FailureReason.PROVIDER_ERROR: "The market data provider returned an error.",
    FailureReason.NO_HISTORY: "The market data provider has no price history for it.",
    FailureReason.CIRCUIT_OPEN: "The market data provider keeps failing, so calls are paused.",
    FailureReason.BUDGET_EXHAUSTED: "The daily request budget for market data is used up.",
}
_UNAVAILABLE_REASONS = {
    UnavailableReason.CIRCUIT_OPEN: "The market data provider keeps failing, so calls are paused.",
    UnavailableReason.BUDGET_EXHAUSTED: "The daily request budget for market data is used up.",
}
DISPLAY_ZONE = ZoneInfo("Europe/Amsterdam")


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
    removed = len(symbol_ids) - len(names)
    shown = ", ".join(names[:MAX_NAMED_SYMBOLS])
    extra = len(names) - MAX_NAMED_SYMBOLS
    if extra > 0:
        shown += f" and {extra} more"
    if removed:
        note = f"{removed} removed Symbol(s)"
        shown = f"{shown} and {note}" if shown else note
    return shown


def _failure_link(
    symbol_ids: list[UUID], summaries: Mapping[SymbolId, SymbolSummary]
) -> NotificationLink:
    if len(symbol_ids) == 1 and SymbolId(symbol_ids[0]) in summaries:
        return NotificationLink(LinkScreen.SYMBOL, str(symbol_ids[0]))
    return NotificationLink(LinkScreen.SYMBOLS)


def _local(moment: datetime) -> datetime:
    return moment.astimezone(DISPLAY_ZONE)


def _label(label: ValuationLabel) -> str:
    return label.value.replace("_", " ")


def label_changed_request(
    event: ValuationLabelChanged, summaries: Mapping[SymbolId, SymbolSummary]
) -> NotificationRequest:
    """D03: "<name>: <old> → <new> (score <±n>).", linking to the Symbol screen; one per Symbol,
    price date and change (dedup key), so a second change on a price date is still told."""
    summary = summaries.get(SymbolId(event.symbol_id))
    name = REMOVED_SYMBOL if summary is None else summary.name
    return NotificationRequest(
        NotificationKind.VALUATION_LABEL_CHANGED,
        Severity.INFO,
        LABEL_CHANGED_TITLE,
        f"{name}: {_label(event.old_label)} → {_label(event.new_label)} (score {event.score:+d}).",
        link=NotificationLink(LinkScreen.SYMBOL, str(event.symbol_id)),
        source_event_id=event.event_id,
        dedup_key=(
            f"label:{event.symbol_id}:{event.last_price_date.isoformat()}"
            f":{event.old_label.value}:{event.new_label.value}"
        ),
    )


def subscriptions(marketdata: MarketdataApi) -> list[Subscription[Any]]:
    async def on_price_update_failed(event: PriceUpdateFailed, ctx: HandlerContext) -> None:
        summaries = await marketdata.symbol_summaries([SymbolId(i) for i in event.symbol_ids])
        reason = _FAILURE_REASONS.get(event.reason, "The prices could not be updated.")
        message = f"{reason} Symbols: {_named(event.symbol_ids, summaries)}."
        if event.data_as_of is not None:
            message += f" The stored data is dated {event.data_as_of.isoformat()}."
        else:
            message += f" The update failed on {_local(event.occurred_at):%Y-%m-%d}."
        await _raise(ctx)(
            NotificationKind.PRICE_UPDATE_FAILED,
            Severity.WARNING,
            PRICE_UPDATE_FAILED_TITLE,
            message,
            link=_failure_link(event.symbol_ids, summaries),
            source_event_id=event.event_id,
        )

    async def on_provider_unavailable(event: ProviderUnavailable, ctx: HandlerContext) -> None:
        reason = _UNAVAILABLE_REASONS.get(event.reason, "The market data provider is unavailable.")
        if event.until is None:
            retry = "It will be retried later."
        else:
            retry = (
                f"It will be retried after {_local(event.until):%Y-%m-%d %H:%M} (Amsterdam time)."
            )
        await _raise(ctx)(
            NotificationKind.PROVIDER_UNAVAILABLE,
            Severity.WARNING,
            PROVIDER_UNAVAILABLE_TITLE,
            f"{reason} {retry}",
            source_event_id=event.event_id,
        )

    async def on_valuation_labels_changed(
        events: Sequence[ValuationLabelChanged], ctx: HandlerContext
    ) -> None:
        # One name lookup and one insert for a whole pass, whatever the number of Symbols.
        summaries = await marketdata.symbol_summaries(
            list(dict.fromkeys(SymbolId(e.symbol_id) for e in events))
        )
        await _raise(ctx).raise_all([label_changed_request(e, summaries) for e in events])

    return [
        subscribe_many(
            ValuationLabelChanged,
            "notifications.raise_on_valuation_label_changed",
            "notifications",
            on_valuation_labels_changed,
        ),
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

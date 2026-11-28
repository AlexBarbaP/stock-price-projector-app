"""Event subscriptions of the notifications module, collected by `app.platform.app_factory`.

Handlers run in the dispatcher's transaction on the `notifications` schema and never commit or
roll back the `HandlerContext` session. Titles and messages are never logged.
"""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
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
from app.platform.step_metrics import MetricValue, StepMetrics, step_metrics
from app.ports.events import (
    EventDeadLettered,
    HandlerContext,
    Subscription,
    subscribe,
    subscribe_many,
)
from app.shared_kernel.rounding import round_money
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.api import ValuationLabel, ValuationLabelChanged
from app.withdrawal.application.api import LimitPriceReached, PlanMonthStarted

DEAD_LETTER_TITLE = "Background task failed after retries"
PRICE_UPDATE_FAILED_TITLE = "Price update failed — using stored data"
PROVIDER_UNAVAILABLE_TITLE = "Provider limit reached"
LABEL_CHANGED_TITLE = "Valuation label changed"
PLAN_MONTH_STARTED_TITLE = "New plan month"
LIMIT_PRICE_REACHED_TITLE = "Limit price reached"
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
MARKET_DATA_SETTINGS_LINK = NotificationLink(LinkScreen.MARKET_DATA_SETTINGS)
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
        NotificationRequest(
            NotificationKind.EVENT_DEAD_LETTERED,
            Severity.ERROR,
            DEAD_LETTER_TITLE,
            message,
            source_event_id=event.event_id,
            reference=short_reference(event.dead_event_id),
        )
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


def _local(moment: datetime) -> datetime:
    return moment.astimezone(DISPLAY_ZONE)


def _label(label: ValuationLabel) -> str:
    return label.value.replace("_", " ")


def label_changed_request(
    event: ValuationLabelChanged, summaries: Mapping[SymbolId, SymbolSummary]
) -> NotificationRequest:
    """D03: "<name>: <old> → <new> (score <±n>).", linking to the Symbol screen; one per
    announced change. No dedup key: a redelivery is stopped by the inbox and `source_event_id`,
    and a change back and forth on one price date must be told each time."""
    summary = summaries.get(SymbolId(event.symbol_id))
    name = REMOVED_SYMBOL if summary is None else summary.name
    return NotificationRequest(
        NotificationKind.VALUATION_LABEL_CHANGED,
        Severity.INFO,
        LABEL_CHANGED_TITLE,
        f"{name}: {_label(event.old_label)} → {_label(event.new_label)} (score {event.score:+d}).",
        link=NotificationLink(LinkScreen.SYMBOL, str(event.symbol_id)),
        source_event_id=event.event_id,
    )


_MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
"""Fixed English names: `calendar.month_name` follows the process locale."""


def plan_month_started_request(event: PlanMonthStarted) -> NotificationRequest:
    """D03: "<Month> plan is ready: sell ≈ €<amount>." (or "nothing to sell this month."),
    linking to the Withdrawal plan. The key `month:<YYYY-MM>` is one per plan month, so a
    second event for the same month is a no-op and a later month is never swallowed."""
    year, month = (int(part) for part in event.plan_month.split("-"))
    name = _MONTH_NAMES[month - 1]
    if event.month_amount is None or event.month_amount <= 0:
        outcome = "nothing to sell this month."
    else:
        outcome = f"sell ≈ €{round_money(event.month_amount):,.2f}."
    return NotificationRequest(
        NotificationKind.PLAN_MONTH_STARTED,
        Severity.INFO,
        PLAN_MONTH_STARTED_TITLE,
        f"{name} {year} plan is ready: {outcome}",
        link=NotificationLink(LinkScreen.WITHDRAWAL_PLAN),
        source_event_id=event.event_id,
        dedup_key=f"month:{event.plan_month}",
    )


def limit_price_reached_request(
    event: LimitPriceReached, summaries: Mapping[SymbolId, SymbolSummary]
) -> NotificationRequest:
    """D03: "<name> closed at €<close>, above this month's limit €<limit>.", linking to the
    Withdrawal plan. The key `limit:<symbol>:<YYYY-MM>` makes it one per Symbol per plan month
    however many days the close stays above; the next plan month has a new key."""
    summary = summaries.get(SymbolId(event.symbol_id))
    name = REMOVED_SYMBOL if summary is None else summary.name
    return NotificationRequest(
        NotificationKind.LIMIT_PRICE_REACHED,
        Severity.INFO,
        LIMIT_PRICE_REACHED_TITLE,
        f"{name} closed at €{round_money(event.close):,.2f}, "
        f"above this month's limit €{round_money(event.limit_price):,.2f}.",
        link=NotificationLink(LinkScreen.WITHDRAWAL_PLAN),
        source_event_id=event.event_id,
        dedup_key=f"limit:{event.symbol_id}:{event.plan_month}",
    )


def _step(
    events: Sequence[ValuationLabelChanged | PlanMonthStarted | LimitPriceReached],
) -> AbstractContextManager[StepMetrics]:
    """The metrics line of one notifications handler pass: the event type, the number of events,
    the daily job run of the newest event that has one and, where the newest event carries it,
    its trading day. Only events of a run's latest day are published, so `is_latest` is true when
    any event of the pass belongs to a daily run. A pass of settings-rerun events alone has no
    job run and no run to be the latest of: `is_latest` is None."""
    newest = events[-1]
    job_run_id = next((e.job_run_id for e in reversed(events) if e.job_run_id is not None), None)
    fields: dict[str, MetricValue] = {
        "event_type": type(newest).event_type,
        "events_received": len(events),
        "is_latest": True if job_run_id is not None else None,
    }
    if isinstance(newest, ValuationLabelChanged):
        fields["trading_day"] = newest.last_price_date
    elif isinstance(newest, LimitPriceReached):
        fields["trading_day"] = newest.price_date
    return step_metrics("notifications", job_run_id, **fields)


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
            NotificationRequest(
                NotificationKind.PRICE_UPDATE_FAILED,
                Severity.WARNING,
                PRICE_UPDATE_FAILED_TITLE,
                message,
                link=MARKET_DATA_SETTINGS_LINK,
                source_event_id=event.event_id,
            )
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
            NotificationRequest(
                NotificationKind.PROVIDER_UNAVAILABLE,
                Severity.WARNING,
                PROVIDER_UNAVAILABLE_TITLE,
                f"{reason} {retry}",
                link=MARKET_DATA_SETTINGS_LINK,
                source_event_id=event.event_id,
            )
        )

    async def on_valuation_labels_changed(
        events: Sequence[ValuationLabelChanged], ctx: HandlerContext
    ) -> None:
        # One name lookup and one insert for a whole pass, whatever the number of Symbols.
        with _step(events) as metrics:
            summaries = await marketdata.symbol_summaries(
                list(dict.fromkeys(SymbolId(e.symbol_id) for e in events))
            )
            metrics.set(
                notifications_raised=await _raise(ctx).raise_all(
                    [label_changed_request(e, summaries) for e in events]
                )
            )

    async def on_plan_months_started(
        events: Sequence[PlanMonthStarted], ctx: HandlerContext
    ) -> None:
        with _step(events) as metrics:
            metrics.set(
                notifications_raised=await _raise(ctx).raise_all(
                    [plan_month_started_request(e) for e in events]
                )
            )

    async def on_limit_prices_reached(
        events: Sequence[LimitPriceReached], ctx: HandlerContext
    ) -> None:
        with _step(events) as metrics:
            summaries = await marketdata.symbol_summaries(
                list(dict.fromkeys(SymbolId(e.symbol_id) for e in events))
            )
            metrics.set(
                notifications_raised=await _raise(ctx).raise_all(
                    [limit_price_reached_request(e, summaries) for e in events]
                )
            )

    return [
        subscribe_many(
            LimitPriceReached,
            "notifications.raise_on_limit_price_reached",
            "notifications",
            on_limit_prices_reached,
        ),
        subscribe_many(
            PlanMonthStarted,
            "notifications.raise_on_plan_month_started",
            "notifications",
            on_plan_months_started,
        ),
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

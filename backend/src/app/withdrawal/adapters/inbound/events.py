"""Event subscriptions of the withdrawal module, collected by `app.platform.app_factory`.

The target and scaling commands publish `YearlyTargetSet` / `ValuationScalingSet`; these
handlers recalculate the plan in the dispatcher's transaction, so a failed recalculation never
loses the saved target or multipliers (ADR 0018). Redelivery is a no-op twice over: the inbox,
and the inputs fingerprint.
"""

from collections.abc import Callable
from typing import Any

from app.portfolio.application.api import (
    PortfolioApi,
    TransactionDeleted,
    TransactionEdited,
    TransactionRecorded,
    TransactionsImported,
)
from app.ports.events import HandlerContext, Subscription, subscribe
from app.ports.ids import IdGenerator
from app.valuation.application.api import ValuationApi, ValuationSettingsChanged
from app.withdrawal.adapters.inbound.wiring import build_recalculate
from app.withdrawal.application.api import ValuationScalingSet, YearlyTargetSet
from app.withdrawal.application.recalculate_plan import RecalculatePlan, owner_today
from app.withdrawal.domain.plan_snapshot import PlanTrigger

MODULE = "withdrawal"

# Catch-up (ADR 0041) is off for every subscription here. A recalculation reads the current
# portfolio and valuations, not the event, so replaying history after the module first
# subscribes would add nothing: the first view of the plan (`first-view`) computes it, and the
# inputs fingerprint makes any extra run a no-op.


def subscriptions(
    portfolio: Callable[[], PortfolioApi],
    valuation: Callable[[], ValuationApi],
    ids: IdGenerator,
    on_commit: Callable[[], None],
) -> list[Subscription[Any]]:
    """`portfolio` and `valuation` are read on each call, so the app (or a test) can set them
    after the dispatcher is built."""

    def recalculate(ctx: HandlerContext) -> RecalculatePlan:
        return build_recalculate(ctx.session, portfolio(), valuation(), ctx.clock, ids, on_commit)

    return [
        *_own_subscriptions(recalculate),
        *_input_subscriptions(recalculate),
    ]


type _Recalculate = Callable[[HandlerContext], RecalculatePlan]


def _own_subscriptions(recalculate: _Recalculate) -> list[Subscription[Any]]:
    async def on_target_set(event: YearlyTargetSet, ctx: HandlerContext) -> None:
        await recalculate(ctx).execute(PlanTrigger.TARGET_CHANGED, year=event.year)

    async def on_scaling_set(_event: ValuationScalingSet, ctx: HandlerContext) -> None:
        await recalculate(ctx).execute(PlanTrigger.SCALING_CHANGED)

    return [
        subscribe(YearlyTargetSet, "withdrawal.recalculate_on_target_set", MODULE, on_target_set),
        subscribe(
            ValuationScalingSet, "withdrawal.recalculate_on_scaling_set", MODULE, on_scaling_set
        ),
    ]


def _input_subscriptions(recalculate: _Recalculate) -> list[Subscription[Any]]:
    """What the plan reads: Portfolio transactions and the valuation settings."""

    async def recalculate_for_years(
        ctx: HandlerContext, trigger: PlanTrigger, trade_years: set[int]
    ) -> None:
        """A transaction outside the current Withdrawal year cannot change the year's plan."""
        if owner_today(ctx.clock).year in trade_years:
            await recalculate(ctx).execute(trigger)

    async def on_recorded(event: TransactionRecorded, ctx: HandlerContext) -> None:
        years = {event.transaction.trade_date.year}
        await recalculate_for_years(ctx, PlanTrigger.TRANSACTIONS_CHANGED, years)

    async def on_edited(event: TransactionEdited, ctx: HandlerContext) -> None:
        years = {event.before.trade_date.year, event.after.trade_date.year}
        await recalculate_for_years(ctx, PlanTrigger.TRANSACTIONS_CHANGED, years)

    async def on_deleted(event: TransactionDeleted, ctx: HandlerContext) -> None:
        years = {event.transaction.trade_date.year}
        await recalculate_for_years(ctx, PlanTrigger.TRANSACTIONS_CHANGED, years)

    async def on_imported(event: TransactionsImported, ctx: HandlerContext) -> None:
        years = {t.trade_date.year for t in event.transactions}
        await recalculate_for_years(ctx, PlanTrigger.TRANSACTIONS_CHANGED, years)

    async def on_valuation_settings_changed(
        _event: ValuationSettingsChanged, ctx: HandlerContext
    ) -> None:
        await recalculate(ctx).execute(PlanTrigger.VALUATION_SETTINGS_CHANGED)

    return [
        subscribe(TransactionRecorded, "withdrawal.recalculate_on_recorded", MODULE, on_recorded),
        subscribe(TransactionEdited, "withdrawal.recalculate_on_edited", MODULE, on_edited),
        subscribe(TransactionDeleted, "withdrawal.recalculate_on_deleted", MODULE, on_deleted),
        subscribe(TransactionsImported, "withdrawal.recalculate_on_imported", MODULE, on_imported),
        subscribe(
            ValuationSettingsChanged,
            "withdrawal.recalculate_on_valuation_settings_changed",
            MODULE,
            on_valuation_settings_changed,
        ),
    ]

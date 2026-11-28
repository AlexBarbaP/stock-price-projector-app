"""Event subscriptions of the withdrawal module, collected by `app.platform.app_factory`.

The target and scaling commands publish `YearlyTargetSet` / `ValuationScalingSet`; these
handlers recalculate the plan in the dispatcher's transaction, so a failed recalculation never
loses the saved target or multipliers (ADR 0018). Redelivery is a no-op twice over: the inbox,
and the inputs fingerprint.
"""

from collections.abc import Callable, Sequence
from typing import Any

from app.marketdata.application.api import MarketdataApi
from app.platform.step_metrics import step_metrics
from app.portfolio.application.api import (
    PortfolioApi,
    TransactionDeleted,
    TransactionEdited,
    TransactionRecorded,
    TransactionsImported,
)
from app.ports.compute import ComputeExecutor
from app.ports.events import HandlerContext, Subscription, subscribe, subscribe_many
from app.ports.ids import IdGenerator
from app.valuation.application.api import (
    RecalculationSource,
    ValuationApi,
    ValuationSettingsChanged,
    ValuationsRecalculated,
)
from app.withdrawal.adapters.inbound.wiring import (
    build_daily_plan,
    build_recalculate,
    project_longevity,
)
from app.withdrawal.adapters.outbound.lifetime_snapshots import SqlLifetimeSnapshots
from app.withdrawal.adapters.outbound.stores import SqlWithdrawalYearRepository
from app.withdrawal.application.api import (
    PlanRecalculated,
    ValuationScalingSet,
    YearlyTargetSet,
)
from app.withdrawal.application.ports.outbound.longevity_cache import LongevityCache
from app.withdrawal.application.recalculate_daily_plan import RecalculatedDay
from app.withdrawal.application.recalculate_plan import RecalculatePlan
from app.withdrawal.application.refresh_lifetime_snapshot import RefreshLifetimeSnapshot
from app.withdrawal.domain.plan_snapshot import PlanTrigger

MODULE = "withdrawal"

# The transaction subscriptions catch up (ADR 0041): a transaction recorded before they existed
# still reaches the plan. Each is a batch handler, so catch-up costs one recalculation per
# handler per batch of events, and the inputs fingerprint stores a snapshot only if the plan
# inputs changed. The valuation-settings subscription does not catch up.


def subscriptions(
    portfolio: Callable[[], PortfolioApi],
    valuation: Callable[[], ValuationApi],
    marketdata: Callable[[], MarketdataApi],
    longevity_cache: Callable[[], LongevityCache],
    ids: IdGenerator,
    on_commit: Callable[[], None],
    compute: ComputeExecutor,
) -> list[Subscription[Any]]:
    """`portfolio`, `valuation`, `marketdata` and `longevity_cache` (the app's own, shared with
    HTTP) are read on each call, so the app (or a test) can set them after the dispatcher is
    built. `compute` runs the model work off the event loop."""

    def recalculate(ctx: HandlerContext) -> RecalculatePlan:
        return build_recalculate(ctx.session, portfolio(), valuation(), ctx.clock, ids, on_commit)

    def refresh(ctx: HandlerContext) -> RefreshLifetimeSnapshot:
        years = SqlWithdrawalYearRepository(ctx.session)
        project = project_longevity(
            years, portfolio(), marketdata(), valuation(), ctx.clock, longevity_cache(), compute
        )
        return RefreshLifetimeSnapshot(years, project, SqlLifetimeSnapshots(ctx.session), ctx.clock)

    async def on_plan_recalculated(events: Sequence[PlanRecalculated], ctx: HandlerContext) -> None:
        """The year's Lifetime snapshot at its saved target (latest wins; redelivery rewrites
        the same row). A catch-up's snapshots refresh each year once."""
        for year in dict.fromkeys(e.year for e in events):
            await refresh(ctx).execute(year)

    async def on_valuations_recalculated(
        events: Sequence[ValuationsRecalculated], ctx: HandlerContext
    ) -> None:
        """The daily recalculation of a pass of trading days. A settings rerun
        (`ValuationSettingsChanged` already recalculates the plan) and the Symbol lists are
        ignored: a non-latest catch-up day may carry none."""
        days = [
            RecalculatedDay(e.trading_day, e.is_latest, e.job_run_id)
            for e in events
            if e.source is RecalculationSource.DAILY
        ]
        if not days:
            return
        latest = max(days, key=lambda d: d.trading_day)
        with step_metrics(
            "withdrawal",
            latest.job_run_id,
            trading_day=latest.trading_day,
            is_latest=latest.is_latest,
        ) as metrics:
            done = await build_daily_plan(
                ctx.session, portfolio(), valuation(), marketdata(), ctx.clock, ids, on_commit
            ).execute(days)
            metrics.set(
                trading_days=len(days),
                plans_stored=done.plans_stored,
                plan_months_announced=done.months_announced,
                limit_prices_reached=done.limits_reached,
            )

    return [
        subscribe_many(
            ValuationsRecalculated,
            "withdrawal.recalculate_on_valuations_recalculated",
            MODULE,
            on_valuations_recalculated,
        ),
        *_own_subscriptions(recalculate),
        *_input_subscriptions(recalculate),
        subscribe_many(
            PlanRecalculated,
            "withdrawal.refresh_lifetime_snapshot",
            MODULE,
            on_plan_recalculated,
        ),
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
    """What the plan reads: Portfolio transactions (any trade date, since holdings are
    cumulative) and the valuation settings. A batch of events recalculates once (a failed
    batch is retried per event); the inputs fingerprint stores nothing when they did not change."""

    async def on_transactions(_events: Sequence[Any], ctx: HandlerContext) -> None:
        await recalculate(ctx).execute(PlanTrigger.TRANSACTIONS_CHANGED)

    async def on_valuation_settings_changed(
        _events: Sequence[ValuationSettingsChanged], ctx: HandlerContext
    ) -> None:
        await recalculate(ctx).execute(PlanTrigger.VALUATION_SETTINGS_CHANGED)

    return [
        subscribe_many(
            event_type,
            f"withdrawal.recalculate_on_{name}",
            MODULE,
            on_transactions,
            catch_up=True,
        )
        for event_type, name in (
            (TransactionRecorded, "recorded"),
            (TransactionEdited, "edited"),
            (TransactionDeleted, "deleted"),
            (TransactionsImported, "imported"),
        )
    ] + [
        subscribe_many(
            ValuationSettingsChanged,
            "withdrawal.recalculate_on_valuation_settings_changed",
            MODULE,
            on_valuation_settings_changed,
        ),
    ]

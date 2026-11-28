"""Event subscriptions of the valuation module, collected by `app.platform.app_factory`.

Handlers run in the dispatcher's transaction on the `valuation` schema and never commit or roll
back the `HandlerContext` session. The PricesUpdated subscription refreshes the label board and
publishes nothing (Grill Decision 15); it catches up (ADR 0041), so a Symbol priced before it
existed still gets a board entry. Redelivery is a no-op twice over: the inbox, and a refresh
that finds no change. A settings change reruns the daily recalculation once per batch of events;
if a batch fails, the dispatcher retries it one event at a time, so a rerun per event.

The DailyPricesUpdated subscription is the daily recalculation (spec 12): it announces label
changes, precomputes the sell-window projections and publishes `ValuationsRecalculated`. It
does not catch up, so old trading days are never replayed as alerts. A pass's events go in one
batch call, oldest trading day first.
"""

from collections.abc import Callable, Sequence
from typing import Any

from app.marketdata.application.api import DailyPricesUpdated, MarketdataApi, PricesUpdated
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.step_metrics import MetricValue, step_metrics
from app.ports.compute import ComputeExecutor
from app.ports.events import HandlerContext, Subscription, subscribe_many
from app.ports.ids import IdGenerator
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.outbound.database import SCHEMA
from app.valuation.adapters.outbound.label_board_store import SqlLabelBoardRepository
from app.valuation.adapters.outbound.marketdata_prices import MarketdataPriceSeries
from app.valuation.adapters.outbound.projection_cache_store import SqlProjectionCache
from app.valuation.adapters.outbound.settings_store import SqlValuationSettingsRepository
from app.valuation.application.api import ValuationSettingsChanged
from app.valuation.application.ports.outbound.failure_reporter import FailureReporter
from app.valuation.application.precompute_projections import PrecomputeProjections
from app.valuation.application.recalculate_daily_labels import (
    DailyRecalculation,
    PricedDay,
    RecalculateDailyLabels,
)
from app.valuation.application.refresh_valuation_labels import RefreshValuationLabels
from app.valuation.application.window_valuations import GetWindowValuations
from app.valuation.domain.sell_window import SellWindow


def build_refresh(
    ctx: HandlerContext, marketdata: MarketdataApi, compute: ComputeExecutor
) -> RefreshValuationLabels:
    return RefreshValuationLabels(
        GetWindowValuations(
            MarketdataPriceSeries(marketdata), SqlValuationSettingsRepository(ctx.session), compute
        ),
        SqlLabelBoardRepository(ctx.session),
    )


def build_daily_recalculation(
    ctx: HandlerContext,
    marketdata: MarketdataApi,
    failures: FailureReporter,
    ids: IdGenerator,
    on_commit: Callable[[], None],
    compute: ComputeExecutor,
) -> RecalculateDailyLabels:
    prices = MarketdataPriceSeries(marketdata)
    settings = SqlValuationSettingsRepository(ctx.session)
    return RecalculateDailyLabels(
        prices,
        settings,
        SqlLabelBoardRepository(ctx.session),
        OutboxEventPublisher(ctx.session, SCHEMA, on_commit),
        PrecomputeProjections(
            prices,
            settings,
            SqlProjectionCache(ctx.session),
            ctx.clock,
            SellWindow.PRESETS,
            compute,
        ),
        failures,
        ctx.clock,
        ids,
        compute,
    )


def _recalculation_fields(done: DailyRecalculation) -> dict[str, MetricValue]:
    """The metrics fields both recalculation handlers share."""
    return {
        "symbols_recalculated": done.recalculated,
        "symbols_failed": done.failed,
        "labels_announced": done.announced,
        "cache_entries_written": done.cache_written,
        "cache_entries_pruned": done.cache_pruned,
    }


def subscriptions(
    marketdata: MarketdataApi,
    *,
    failures: Callable[[], FailureReporter],
    ids: IdGenerator,
    on_commit: Callable[[], None],
    compute: ComputeExecutor,
) -> list[Subscription[Any]]:
    """`failures` is read on each call, so the app can build its reporter after the
    dispatcher. `compute` runs the model work off the event loop."""

    async def on_prices_updated(events: Sequence[PricesUpdated], ctx: HandlerContext) -> None:
        # One batch for a whole pass (catch-up, the daily job); a Symbol priced more than once
        # in it is valued once. The daily job's own events (a trading day is set) are left to
        # the daily recalculation, which values each day once, unless the Symbol has no entry.
        symbol_ids = list(dict.fromkeys(SymbolId(e.symbol_id) for e in events))
        owned_by_daily_run = {SymbolId(e.symbol_id) for e in events if e.trading_day is not None}
        await build_refresh(ctx, marketdata, compute)(
            symbol_ids, owned_by_daily_run=owned_by_daily_run
        )

    async def on_settings_changed(
        events: Sequence[ValuationSettingsChanged], ctx: HandlerContext
    ) -> None:
        # One rerun per batch: it reads the current settings, so every save in the batch is
        # covered by it (a failed batch falls back to one rerun per event, each reading the
        # then-current settings). No daily run exists, so the line has no correlation ID.
        with step_metrics("valuation", None, source="settings") as metrics:
            rerun = build_daily_recalculation(ctx, marketdata, failures(), ids, on_commit, compute)
            done = await rerun.rerun(await marketdata.added_symbol_ids())
            metrics.set(settings_events=len(events), **_recalculation_fields(done))

    async def on_daily_prices_updated(
        events: Sequence[DailyPricesUpdated], ctx: HandlerContext
    ) -> None:
        days = [
            PricedDay(
                e.trading_day,
                tuple(SymbolId(s) for s in e.symbol_ids),
                e.is_latest,
                e.job_run_id,
            )
            for e in events
        ]
        latest = max(days, key=lambda d: d.trading_day)
        with step_metrics(
            "valuation",
            latest.job_run_id,
            trading_day=latest.trading_day,
            is_latest=latest.is_latest,
        ) as metrics:
            done = await build_daily_recalculation(
                ctx, marketdata, failures(), ids, on_commit, compute
            )(days)
            metrics.set(trading_days=len(days), **_recalculation_fields(done))

    return [
        subscribe_many(
            DailyPricesUpdated,
            "valuation.recalculate_labels_on_daily_prices_updated",
            "valuation",
            on_daily_prices_updated,
        ),
        subscribe_many(
            PricesUpdated,
            "valuation.refresh_labels_on_prices_updated",
            "valuation",
            on_prices_updated,
            catch_up=True,
        ),
        # The name is the inbox identity: it no longer says "refresh" (the handler reruns the
        # recalculation and precompute) but renaming it would replay delivered events.
        subscribe_many(
            ValuationSettingsChanged,
            "valuation.refresh_labels_on_settings_changed",
            "valuation",
            on_settings_changed,
        ),
    ]

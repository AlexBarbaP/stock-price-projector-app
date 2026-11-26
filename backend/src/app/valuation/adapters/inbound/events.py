"""Event subscriptions of the valuation module, collected by `app.platform.app_factory`.

Handlers run in the dispatcher's transaction on the `valuation` schema and never commit or roll
back the `HandlerContext` session. Both refresh the label board and publish nothing (Grill
Decision 15). The PricesUpdated subscription catches up (ADR 0041), so a Symbol priced before
it existed still gets a board entry. Redelivery is a no-op twice over: the inbox, and a refresh
that finds no change.
"""

from collections.abc import Sequence
from typing import Any

from app.marketdata.application.api import MarketdataApi, PricesUpdated
from app.ports.events import HandlerContext, Subscription, subscribe, subscribe_many
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.outbound.label_board_store import SqlLabelBoardRepository
from app.valuation.adapters.outbound.marketdata_prices import MarketdataPriceSeries
from app.valuation.adapters.outbound.settings_store import SqlValuationSettingsRepository
from app.valuation.application.api import ValuationSettingsChanged
from app.valuation.application.refresh_valuation_labels import RefreshValuationLabels
from app.valuation.application.window_valuations import GetWindowValuations


def build_refresh(ctx: HandlerContext, marketdata: MarketdataApi) -> RefreshValuationLabels:
    return RefreshValuationLabels(
        GetWindowValuations(
            MarketdataPriceSeries(marketdata), SqlValuationSettingsRepository(ctx.session)
        ),
        SqlLabelBoardRepository(ctx.session),
    )


def subscriptions(marketdata: MarketdataApi) -> list[Subscription[Any]]:
    async def on_prices_updated(events: Sequence[PricesUpdated], ctx: HandlerContext) -> None:
        # One batch for a whole pass (catch-up, the daily job); a Symbol priced more than once
        # in it is valued once.
        symbol_ids = list(dict.fromkeys(SymbolId(e.symbol_id) for e in events))
        await build_refresh(ctx, marketdata)(symbol_ids)

    async def on_settings_changed(_event: ValuationSettingsChanged, ctx: HandlerContext) -> None:
        await build_refresh(ctx, marketdata)(await marketdata.added_symbol_ids())

    return [
        subscribe_many(
            PricesUpdated,
            "valuation.refresh_labels_on_prices_updated",
            "valuation",
            on_prices_updated,
            catch_up=True,
        ),
        subscribe(
            ValuationSettingsChanged,
            "valuation.refresh_labels_on_settings_changed",
            "valuation",
            on_settings_changed,
        ),
    ]

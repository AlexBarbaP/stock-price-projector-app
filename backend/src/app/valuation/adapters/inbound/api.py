"""The valuation module's published interface, backed by its own database transactions."""

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.application.api import MarketdataApi
from app.ports.compute import ComputeExecutor
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.outbound.label_board_store import SqlLabelBoardReader
from app.valuation.adapters.outbound.marketdata_prices import MarketdataPriceSeries
from app.valuation.adapters.outbound.marketdata_symbols import MarketdataSymbolCatalog
from app.valuation.adapters.outbound.settings_store import SqlValuationSettingsRepository
from app.valuation.application.label_queries import CurrentLabels
from app.valuation.application.results import SymbolLabelView, WindowValuations
from app.valuation.application.simulate_gbm import (
    GbmSimulationRequest,
    GbmSimulationResult,
    simulate_gbm,
)
from app.valuation.application.window_valuations import GetWindowValuations
from app.valuation.domain.sell_window import SellWindow


class SqlValuationApi:
    """`ValuationApi`: each call runs in a fresh transaction of its own."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        marketdata: MarketdataApi,
        compute: ComputeExecutor,
    ) -> None:
        self._session_factory = session_factory
        self._marketdata = marketdata
        self._compute = compute

    async def window_valuations(
        self, symbol_ids: Sequence[SymbolId], window: SellWindow
    ) -> WindowValuations:
        async with self._session_factory() as session, session.begin():
            return await GetWindowValuations(
                MarketdataPriceSeries(self._marketdata),
                SqlValuationSettingsRepository(session),
                self._compute,
            )(symbol_ids, window)

    async def current_labels(self) -> Sequence[SymbolLabelView]:
        async with self._session_factory() as session, session.begin():
            return await CurrentLabels(
                SqlLabelBoardReader(session), MarketdataSymbolCatalog(self._marketdata)
            )()

    async def simulate_gbm(self, request: GbmSimulationRequest) -> GbmSimulationResult:
        return await self._compute.run(simulate_gbm, request)

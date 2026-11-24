"""The portfolio module's published interface, backed by its own database transactions."""

from collections.abc import Callable, Sequence

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.application.api import MarketdataApi
from app.platform.events.outbox import OutboxEventPublisher
from app.portfolio.adapters.outbound.latest_prices import MarketdataLatestPrices
from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.portfolio.adapters.outbound.symbol_catalog import MarketdataSymbolCatalog
from app.portfolio.adapters.outbound.symbol_references import SqlSymbolReferences
from app.portfolio.adapters.outbound.transactions import SqlTransactionReadModel
from app.portfolio.application.api import (
    CashFlow,
    HoldingsView,
    RecordSell,
    TransactionRecordedResult,
)
from app.portfolio.application.commands.record_sell import record_sell
from app.portfolio.application.commands.record_transaction import RecordTransaction
from app.portfolio.application.queries.cash_flows import ListCashFlows
from app.portfolio.application.queries.holdings import GetHoldings
from app.portfolio.application.queries.symbol_in_use import SymbolInUse
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId


def _no_wake_up() -> None:
    return None


class SqlPortfolioApi:
    """`PortfolioApi`: each call runs in a fresh transaction of its own."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        marketdata: MarketdataApi,
        clock: Clock,
        ids: IdGenerator,
        on_commit: Callable[[], None] = _no_wake_up,
    ) -> None:
        self._session_factory = session_factory
        self._marketdata = marketdata
        self._clock = clock
        self._ids = ids
        self._on_commit = on_commit

    async def holdings(self) -> HoldingsView:
        async with self._session_factory() as session, session.begin():
            return await GetHoldings(
                SqlTransactionReadModel(session),
                MarketdataLatestPrices(self._marketdata),
                MarketdataSymbolCatalog(self._marketdata),
            )()

    async def record_sell(self, command: RecordSell) -> TransactionRecordedResult:
        async with self._session_factory() as session, session.begin():
            record = RecordTransaction(
                SqlLedgerRepository(session),
                MarketdataSymbolCatalog(self._marketdata),
                OutboxEventPublisher(session, "portfolio", self._on_commit),
                self._clock,
                self._ids,
            )
            return await record_sell(record, command)

    async def symbol_in_use(self, symbol_id: SymbolId) -> bool:
        async with self._session_factory() as session, session.begin():
            return await SymbolInUse(SqlSymbolReferences(session))(symbol_id)

    async def cash_flows(self, period: DateRange | None) -> Sequence[CashFlow]:
        async with self._session_factory() as session, session.begin():
            return await ListCashFlows(SqlTransactionReadModel(session))(period)

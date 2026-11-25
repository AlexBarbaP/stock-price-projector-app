"""The one place that builds the performance query from its outbound adapters."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.application.api import MarketdataApi
from app.portfolio.adapters.outbound.close_prices import MarketdataClosePrices
from app.portfolio.adapters.outbound.latest_prices import MarketdataLatestPrices
from app.portfolio.adapters.outbound.transactions import SqlTransactionReadModel
from app.portfolio.application.queries.performance import PortfolioPerformance
from app.shared_kernel.clock import Clock


def build_portfolio_performance(
    session: AsyncSession, marketdata: MarketdataApi, clock: Clock
) -> PortfolioPerformance:
    return PortfolioPerformance(
        SqlTransactionReadModel(session),
        MarketdataClosePrices(marketdata),
        MarketdataLatestPrices(marketdata),
        clock,
    )

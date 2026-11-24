"""The one place that builds the holdings queries from their outbound adapters."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.application.api import MarketdataApi
from app.portfolio.adapters.outbound.latest_prices import MarketdataLatestPrices
from app.portfolio.adapters.outbound.symbol_catalog import MarketdataSymbolCatalog
from app.portfolio.adapters.outbound.transactions import SqlTransactionReadModel
from app.portfolio.application.queries.holdings import GetHolding, GetHoldings


def build_get_holdings(session: AsyncSession, marketdata: MarketdataApi) -> GetHoldings:
    return GetHoldings(
        SqlTransactionReadModel(session),
        MarketdataLatestPrices(marketdata),
        MarketdataSymbolCatalog(marketdata),
    )


def build_get_holding(session: AsyncSession, marketdata: MarketdataApi) -> GetHolding:
    return GetHolding(
        SqlTransactionReadModel(session),
        MarketdataLatestPrices(marketdata),
        MarketdataSymbolCatalog(marketdata),
    )

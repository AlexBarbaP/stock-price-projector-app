"""`SymbolUsage` over portfolio's published interface."""

from app.portfolio.application.api import PortfolioApi
from app.shared_kernel.symbol_id import SymbolId


class PortfolioSymbolUsage:
    def __init__(self, portfolio: PortfolioApi) -> None:
        self._portfolio = portfolio

    async def in_use(self, symbol_id: SymbolId) -> bool:
        return await self._portfolio.symbol_in_use(symbol_id)

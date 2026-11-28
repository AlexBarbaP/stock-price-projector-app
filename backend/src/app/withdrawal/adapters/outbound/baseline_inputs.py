"""The Baseline comparison's ports over `portfolio`'s and `marketdata`'s published interfaces."""

from collections.abc import Mapping, Sequence

from app.marketdata.application.api import MarketdataApi
from app.portfolio.application.api import PortfolioApi, TransactionType
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.application.errors import CurrencyNotSupportedError
from app.withdrawal.application.ports.outbound.baseline_inputs import YearMonth
from app.withdrawal.domain.baseline_comparison import EUR, SaleInYear


class PortfolioApiSaleHistory:
    def __init__(self, portfolio: PortfolioApi) -> None:
        self._portfolio = portfolio

    async def sales(self) -> Sequence[SaleInYear]:
        """Sells at their gross amount (quantity x price, fees excluded).

        A sale whose amount rounded to EUR 0.00 sold no euros the baseline could spread: skipped.
        """
        return [
            SaleInYear(
                flow.trade_date, flow.symbol_id, flow.quantity, Money(flow.gross_amount, EUR)
            )
            for flow in await self._portfolio.cash_flows(None)
            if flow.type == TransactionType.SELL
            and flow.symbol_id is not None
            and flow.quantity is not None
            and flow.gross_amount > 0
        ]


class MarketdataFirstCloses:
    def __init__(self, marketdata: MarketdataApi) -> None:
        self._marketdata = marketdata

    async def first_closes(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, Mapping[YearMonth, Money]]:
        """First Quoted close of each month (the close as traded, not split-adjusted).

        Raises `CurrencyNotSupportedError` for a Symbol with closes quoted in another currency.
        """
        batch = await self._marketdata.quoted_close_series_batch(symbol_ids, period)
        result: dict[SymbolId, dict[YearMonth, Money]] = {}
        for symbol_id, series in batch.items():
            if series.points and series.currency != EUR:
                raise CurrencyNotSupportedError(symbol_id, series.currency)
            firsts = result.setdefault(symbol_id, {})
            for point in series.points:  # sorted by day: the first of a month wins
                firsts.setdefault(
                    (point.day.year, point.day.month), Money(point.close, series.currency)
                )
        return result

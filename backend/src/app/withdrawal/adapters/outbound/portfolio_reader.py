"""`PortfolioReader` over `portfolio`'s published `PortfolioApi`."""

from collections.abc import Sequence

from app.portfolio.application.api import PortfolioApi, TransactionType
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.withdrawal.application.ports.outbound.portfolio_reader import (
    HeldEtf,
    RecordedSaleView,
    RecordedWithdrawal,
    WithdrawalKind,
)
from app.withdrawal.domain.plan import EUR

_KINDS = {
    TransactionType.SELL: WithdrawalKind.SALE,
    TransactionType.DIVIDEND: WithdrawalKind.DIVIDEND,
}


class PortfolioApiReader:
    def __init__(self, portfolio: PortfolioApi) -> None:
        self._portfolio = portfolio

    async def held_etfs(self) -> Sequence[HeldEtf]:
        view = await self._portfolio.holdings()
        return [
            HeldEtf(
                row.symbol_id,
                row.shares,
                None if row.current_value is None else Money(row.current_value, EUR),
                row.price_as_of,
            )
            for row in view.rows
        ]

    async def withdrawals(self, period: DateRange) -> Sequence[RecordedWithdrawal]:
        """Sells count at their net proceeds, dividends at their amount (both euro)."""
        return [
            RecordedWithdrawal(flow.trade_date, _KINDS[flow.type], Money(flow.net_amount, EUR))
            for flow in await self._portfolio.cash_flows(period)
            if flow.type in _KINDS
        ]

    async def recorded_sales(self, period: DateRange) -> Sequence[RecordedSaleView]:
        """Sells with their Symbol, shares and price; a row missing one is not a sale to show."""
        return [
            RecordedSaleView(
                flow.transaction_id,
                flow.trade_date,
                flow.symbol_id,
                flow.quantity,
                flow.price,
                flow.net_amount,
            )
            for flow in await self._portfolio.cash_flows(period)
            if flow.type is TransactionType.SELL
            and flow.symbol_id is not None
            and flow.quantity is not None
            and flow.price is not None
        ]

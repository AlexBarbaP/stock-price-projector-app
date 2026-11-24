"""Query: every Transaction as a signed cash flow (the published `cash_flows`)."""

from collections.abc import Sequence
from decimal import Decimal

from app.portfolio.application.api import CashFlow
from app.portfolio.application.ports.outbound.transaction_read_model import TransactionReadModel
from app.portfolio.application.queries.views import TransactionRow
from app.portfolio.domain.transaction import TransactionType
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId


def _net(row: TransactionRow) -> Decimal:
    """Money in is positive: a buy costs gross plus fees, a sell brings gross less fees."""
    match row.type:
        case TransactionType.BUY:
            return -(row.amount + row.fees)
        case TransactionType.SELL:
            return row.amount - row.fees
        case TransactionType.DIVIDEND:
            return row.amount
        case TransactionType.FEE:
            return -row.amount


def _cash_flow(row: TransactionRow) -> CashFlow:
    return CashFlow(
        transaction_id=row.id,
        trade_date=row.trade_date,
        type=row.type,
        symbol_id=None if row.symbol_id is None else SymbolId(row.symbol_id),
        quantity=row.quantity,
        gross_amount=row.amount,
        fees=row.fees,
        net_amount=_net(row),
    )


class ListCashFlows:
    def __init__(self, reader: TransactionReadModel) -> None:
        self._reader = reader

    async def __call__(self, period: DateRange | None) -> Sequence[CashFlow]:
        """One read-model query; sorted by trade date, inclusive of both period ends."""
        return [_cash_flow(row) for row in await self._reader.cash_flows(period)]

"""`SaleRecorder` over `portfolio`'s published `PortfolioApi.record_sell`."""

from app.portfolio.application.api import (
    ConcurrentChangeError,
    InvalidTransactionError,
    NegativeHoldingError,
    PortfolioApi,
    RecordSell,
    SymbolNotTrackedError,
)
from app.shared_kernel.errors import InvalidValueError
from app.withdrawal.application.errors import Oversell, SaleRefusal, SaleRefusedError
from app.withdrawal.application.ports.outbound.sale_recorder import SaleToRecord


class PortfolioApiSaleRecorder:
    def __init__(self, portfolio: PortfolioApi) -> None:
        self._portfolio = portfolio

    async def record(self, sale: SaleToRecord) -> None:
        command = RecordSell(sale.symbol_id, sale.trade_date, sale.quantity, sale.price, sale.fees)
        try:
            await self._portfolio.record_sell(command)
        except NegativeHoldingError as e:
            raise SaleRefusedError(
                str(e),
                kind=SaleRefusal.OVERSELL,
                oversell=Oversell(e.held, e.requested, e.trade_date),
            ) from e
        except SymbolNotTrackedError as e:
            raise SaleRefusedError(
                "This Symbol is not tracked.", kind=SaleRefusal.UNKNOWN_SYMBOL, field="symbol_id"
            ) from e
        except ConcurrentChangeError as e:
            raise SaleRefusedError(
                "The ledger changed meanwhile; try again.", kind=SaleRefusal.CONFLICT
            ) from e
        except InvalidValueError as e:
            field = e.field if isinstance(e, InvalidTransactionError) else None
            raise SaleRefusedError(str(e), kind=SaleRefusal.INVALID, field=field) from e

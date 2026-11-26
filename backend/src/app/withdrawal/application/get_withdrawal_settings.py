"""Query: the current Withdrawal settings (the defaults until first changed)."""

from dataclasses import dataclass
from decimal import Decimal

from app.withdrawal.application.ports.outbound.repositories import WithdrawalSettingsReader


@dataclass(frozen=True, slots=True)
class WithdrawalSettingsView:
    """The Valuation scaling multipliers as stored."""

    overpriced: Decimal
    on_price: Decimal
    underpriced: Decimal


class GetWithdrawalSettings:
    def __init__(self, settings: WithdrawalSettingsReader) -> None:
        self._settings = settings

    async def __call__(self) -> WithdrawalSettingsView:
        scaling = (await self._settings.get()).scaling
        return WithdrawalSettingsView(scaling.overpriced, scaling.on_price, scaling.underpriced)

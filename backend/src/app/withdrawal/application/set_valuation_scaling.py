"""Command: set the three valuation scaling multipliers."""

from decimal import Decimal

from app.withdrawal.application.ports.outbound.repositories import WithdrawalSettingsRepository
from app.withdrawal.domain.portfolio_label import ValuationScaling
from app.withdrawal.domain.withdrawal_settings import WithdrawalSettings


class SetValuationScaling:
    def __init__(self, settings: WithdrawalSettingsRepository) -> None:
        self._settings = settings

    async def __call__(
        self, *, overpriced: Decimal, on_price: Decimal, underpriced: Decimal
    ) -> WithdrawalSettings:
        """Raises `InvalidValueError` when a multiplier is out of range."""
        scaling = ValuationScaling(overpriced, on_price, underpriced)
        updated = (await self._settings.get()).rescale(scaling)
        await self._settings.save(updated)
        return updated

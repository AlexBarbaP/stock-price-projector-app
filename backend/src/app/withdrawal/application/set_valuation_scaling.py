"""Command: set the three valuation scaling multipliers."""

from decimal import Decimal

from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.withdrawal.application.api import ValuationScalingSet
from app.withdrawal.application.ports.outbound.repositories import WithdrawalSettingsRepository
from app.withdrawal.domain.portfolio_label import ValuationScaling
from app.withdrawal.domain.withdrawal_settings import WithdrawalSettings


class SetValuationScaling:
    def __init__(
        self,
        settings: WithdrawalSettingsRepository,
        events: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._settings = settings
        self._events = events
        self._clock = clock
        self._ids = ids

    async def __call__(
        self, *, overpriced: Decimal, on_price: Decimal, underpriced: Decimal
    ) -> WithdrawalSettings:
        """Raises `InvalidValueError` when a multiplier is out of range. Publishes
        `ValuationScalingSet`; the plan recalculates from that event, not here."""
        scaling = ValuationScaling(overpriced, on_price, underpriced)
        updated = (await self._settings.get()).rescale(scaling)
        await self._settings.save(updated)
        await self._events.publish(
            ValuationScalingSet(event_id=self._ids.new_id(), occurred_at=self._clock.now())
        )
        return updated

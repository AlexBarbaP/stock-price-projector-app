"""Command: reset the Valuation scaling to the Scaling defaults; query: the defaults."""

from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.withdrawal.application.api import ValuationScalingSet
from app.withdrawal.application.get_withdrawal_settings import WithdrawalSettingsView
from app.withdrawal.application.ports.outbound.repositories import WithdrawalSettingsRepository
from app.withdrawal.domain.portfolio_label import ValuationScaling
from app.withdrawal.domain.withdrawal_settings import WithdrawalSettings


def default_scaling() -> WithdrawalSettingsView:
    """The Scaling defaults the reset restores."""
    defaults = ValuationScaling()
    return WithdrawalSettingsView(defaults.overpriced, defaults.on_price, defaults.underpriced)


class ResetValuationScaling:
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

    async def __call__(self) -> WithdrawalSettings:
        """Already at the defaults: nothing is saved or published. Otherwise saves them and
        publishes `ValuationScalingSet`; the plan recalculates from that event."""
        current = await self._settings.get()
        reset = current.rescale(ValuationScaling())
        if reset == current:
            return current
        await self._settings.save(reset)
        await self._events.publish(
            ValuationScalingSet(event_id=self._ids.new_id(), occurred_at=self._clock.now())
        )
        return reset

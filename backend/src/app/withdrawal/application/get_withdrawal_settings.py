"""Query: the current Withdrawal settings (the defaults until first changed)."""

from app.withdrawal.application.ports.outbound.repositories import WithdrawalSettingsReader
from app.withdrawal.domain.withdrawal_settings import WithdrawalSettings


class GetWithdrawalSettings:
    def __init__(self, settings: WithdrawalSettingsReader) -> None:
        self._settings = settings

    async def __call__(self) -> WithdrawalSettings:
        return await self._settings.get()

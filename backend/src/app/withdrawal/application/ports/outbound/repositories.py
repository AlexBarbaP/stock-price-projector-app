"""Outbound ports: reading and storing the Withdrawal years and the Withdrawal settings."""

from typing import Protocol

from app.withdrawal.domain.withdrawal_settings import WithdrawalSettings
from app.withdrawal.domain.withdrawal_year import WithdrawalYear


class WithdrawalYearReader(Protocol):
    async def get(self, year: int) -> WithdrawalYear | None:
        """The stored Withdrawal year, or None while no target is set for it."""
        ...


class WithdrawalYearRepository(WithdrawalYearReader, Protocol):
    async def save(self, withdrawal_year: WithdrawalYear) -> None:
        """Insert or replace the year's row."""
        ...


class WithdrawalSettingsReader(Protocol):
    async def get(self) -> WithdrawalSettings:
        """The stored settings (the defaults until first changed)."""
        ...


class WithdrawalSettingsRepository(WithdrawalSettingsReader, Protocol):
    async def save(self, settings: WithdrawalSettings) -> None: ...

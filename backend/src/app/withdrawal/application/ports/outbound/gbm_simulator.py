"""Outbound port: the seeded GBM simulation with monthly withdrawals (adapter over
`ValuationApi.simulate_gbm`; ADR 0045)."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True, slots=True)
class GbmRun:
    """Annual drift and volatility (6 dp) and, per path, the full monthly withdrawals paid."""

    drift_annual: Decimal
    volatility_annual: Decimal
    months_paid: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class GbmRunRequest:
    """`daily_values` oldest first (3 or more, all > 0)."""

    daily_values: Sequence[Decimal]
    start_value: Decimal
    monthly_withdrawal: Decimal
    paths: int
    horizon_months: int
    seed: int


class GbmSimulator(Protocol):
    async def simulate(self, request: GbmRunRequest) -> GbmRun: ...

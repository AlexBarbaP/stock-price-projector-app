"""`GbmSimulator` over `valuation`'s published `ValuationApi.simulate_gbm` (ADR 0045)."""

from app.valuation.application.api import GbmSimulationRequest, ValuationApi
from app.withdrawal.application.ports.outbound.gbm_simulator import GbmRun, GbmRunRequest
from app.withdrawal.domain.longevity import YearlyValues


class ValuationGbmSimulator:
    def __init__(self, valuation: ValuationApi) -> None:
        self._valuation = valuation

    async def simulate(self, request: GbmRunRequest) -> GbmRun:
        result = await self._valuation.simulate_gbm(
            GbmSimulationRequest(
                daily_values=request.daily_values,
                start_value=request.start_value,
                monthly_withdrawal=request.monthly_withdrawal,
                paths=request.paths,
                horizon_months=request.horizon_months,
                seed=request.seed,
            )
        )
        return GbmRun(
            result.drift_annual,
            result.volatility_annual,
            result.months_paid,
            tuple(YearlyValues(y.years, y.p10, y.p50, y.p90) for y in result.yearly_values),
        )

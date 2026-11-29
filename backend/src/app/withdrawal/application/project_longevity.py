"""Query: the Longevity projection of the current holdings at a target (spec 11, Grill
Decisions 4-8 and 15).

The holdings' combined daily value series over the Max period goes to the seeded GBM
(`ValuationApi.simulate_gbm`, ADR 0045) from its last value, withdrawing target ÷ 12 (to the
cent) a month for 10,000 paths over 600 months. The result is cached in process on (Holdings
fingerprint, target, paths, horizon, history stamp): those determine every input, so the same
inputs give the same result. The stamp is one aggregate read (first day, last day, row count per
Symbol), so a cache hit never reads the full history; a new close or a backfill changes it.
The combined series is summed in the compute executor (the GBM runs in valuation's).
"""

from dataclasses import replace

from app.ports.compute import ComputeExecutor
from app.shared_kernel.clock import Clock
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money
from app.withdrawal.application.longevity_results import (
    LONGEVITY_HORIZON_MONTHS,
    LONGEVITY_PATHS,
    LongevityKey,
    LongevityProjection,
    LongevityStatus,
)
from app.withdrawal.application.owner_today import owner_today
from app.withdrawal.application.ports.outbound.gbm_simulator import GbmRunRequest, GbmSimulator
from app.withdrawal.application.ports.outbound.longevity_cache import LongevityCache
from app.withdrawal.application.ports.outbound.portfolio_reader import PortfolioReader
from app.withdrawal.application.ports.outbound.price_history import PriceHistoryReader
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader
from app.withdrawal.domain.longevity import (
    MONTHS_PER_YEAR,
    LongevityResult,
    combined_value_series,
    holdings_fingerprint,
    longevity_seed,
)

MIN_DAILY_VALUES = 3
"""`simulate_gbm` needs 3 or more daily values."""


class ProjectLongevity:
    def __init__(
        self,
        years: WithdrawalYearReader,
        portfolio: PortfolioReader,
        prices: PriceHistoryReader,
        simulator: GbmSimulator,
        cache: LongevityCache,
        clock: Clock,
        compute: ComputeExecutor,
    ) -> None:
        self._years = years
        self._portfolio = portfolio
        self._prices = prices
        self._simulator = simulator
        self._cache = cache
        self._clock = clock
        self._compute = compute

    async def __call__(self, target: Money | None = None) -> LongevityProjection:
        """At `target` (a what-if, never stored), else at the current year's Yearly target."""
        if target is not None:
            return await self.at(target, what_if=True)
        saved = await self._years.get(owner_today(self._clock).year)
        if saved is None:
            return LongevityProjection(LongevityStatus.NO_TARGET, None, what_if=False)
        return await self.at(saved.target, what_if=False)

    async def at(self, target: Money, *, what_if: bool = False) -> LongevityProjection:
        today = owner_today(self._clock)
        shares = {e.symbol_id: e.shares for e in await self._portfolio.held_etfs() if e.shares > 0}
        monthly = Money(round_money(target.amount / MONTHS_PER_YEAR), target.currency)
        if not shares:
            return LongevityProjection(
                LongevityStatus.OK,
                target,
                what_if,
                LongevityResult.no_holdings(LONGEVITY_HORIZON_MONTHS),
                holdings_value=Money.zero(target.currency),
                monthly_withdrawal=monthly,
                today=today,
            )
        symbols = list(shares)
        stamp = await self._prices.history_stamp(symbols)
        if stamp is None:
            return LongevityProjection(LongevityStatus.NO_HISTORY, target, what_if)
        fingerprint = holdings_fingerprint(shares)
        key = LongevityKey(fingerprint, target, LONGEVITY_PATHS, LONGEVITY_HORIZON_MONTHS, stamp)
        cached = self._cache.get(key)
        if cached is not None:
            return replace(cached, what_if=what_if, today=today)
        closes = await self._prices.max_period_closes(symbols)
        series = await self._compute.run(combined_value_series, shares, closes)
        if len(series) < MIN_DAILY_VALUES:
            return LongevityProjection(LongevityStatus.NO_HISTORY, target, what_if)
        last_day = series[-1].day
        run = await self._simulator.simulate(
            GbmRunRequest(
                daily_values=[v.value for v in series],
                start_value=series[-1].value,
                monthly_withdrawal=monthly.amount,
                paths=LONGEVITY_PATHS,
                horizon_months=LONGEVITY_HORIZON_MONTHS,
                seed=longevity_seed(
                    fingerprint, target, LONGEVITY_PATHS, LONGEVITY_HORIZON_MONTHS, last_day
                ),
            )
        )
        projection = LongevityProjection(
            LongevityStatus.OK,
            target,
            what_if,
            LongevityResult.from_months_paid(run.months_paid, LONGEVITY_HORIZON_MONTHS),
            history_start=series[0].day,
            last_price_date=last_day,
            drift_annual=run.drift_annual,
            volatility_annual=run.volatility_annual,
            yearly_values=run.yearly_values,
            holdings_value=Money(round_money(series[-1].value), target.currency),
            monthly_withdrawal=monthly,
            today=today,
        )
        self._cache.put(key, projection)
        return projection

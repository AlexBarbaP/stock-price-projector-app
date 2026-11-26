"""P1 for the Longevity projection (spec 11, ticket 04): under 1 s on the 30-year fake series.

The first tests time the use case on an in-memory price fake. The last ones (`real store`) time
the worst case through the real Postgres price store: 25 held ETFs, 30 years each (the Max
period), 10,000 paths over 600 months and a what-if target; the history read is the dominant
cost there (milestone review M1, S1). A warm cache must skip that read.

The worst case of every input that changes the work: 10,000 paths over the full 600-month
horizon (the projection always takes these), a cold cache, 30 years of history, and many held
ETFs (the combined series sums each one's closes, day by day). The target barely changes the work
(every path takes all 600 steps); both a depleting and a never-depleting one are timed. The
second test times the live projection of `tests.valuation` together with the longevity call, as
the spec words it: the sum of the two best times.
"""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.domain.price import PriceBar
from app.platform.clock import FixedClock
from app.platform.compute import ThreadComputeExecutor
from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.withdrawal.adapters.inbound.wiring import project_longevity
from app.withdrawal.adapters.outbound.longevity_cache import InProcessLongevityCache
from app.withdrawal.application.longevity_results import (
    LongevityKey,
    LongevityProjection,
    LongevityStatus,
)
from app.withdrawal.application.project_longevity import ProjectLongevity
from tests.support.timings import report
from tests.valuation.projection_timing import (
    LONGEST_WINDOW,
    MAX_PERIOD,
    P1_BUDGET_SECONDS,
    fake_daily_series,
    time_call,
    time_projection,
)
from tests.withdrawal.fakes import FakeMarketdata, FakePortfolio, FakeValuation, holding, symbol
from tests.withdrawal.test_project_longevity import FakeYears

EUR = Currency("EUR")
MANY_HOLDINGS = 25
COMPUTE = ThreadComputeExecutor()
_CLOCK = FixedClock(datetime(2026, 1, 2, 12, tzinfo=UTC))


def _portfolio_of(holdings: int) -> tuple[FakePortfolio, FakeMarketdata]:
    """`holdings` ETFs of 100 shares, each on its own seeded 30-year fake series."""
    portfolio, marketdata = FakePortfolio(), FakeMarketdata()
    for n in range(holdings):
        s = symbol(0x100 + n)
        series = fake_daily_series(seed=8 + n)
        marketdata.closes[s] = {
            d: Decimal(f"{c:.4f}") for d, c in zip(series.dates, series.closes, strict=True)
        }
        portfolio.rows.append(holding(s, "100", None))
    return portfolio, marketdata


def _cold(portfolio: FakePortfolio, marketdata: FakeMarketdata) -> ProjectLongevity:
    """A fresh cache each call, so every timed run simulates."""

    class _Cold(InProcessLongevityCache):
        def get(self, key: object) -> None:  # pyright: ignore[reportIncompatibleMethodOverride] - always misses
            return None

    return project_longevity(
        FakeYears(), portfolio, marketdata, FakeValuation(), _CLOCK, _Cold(), COMPUTE
    )


@pytest.mark.parametrize(
    ("holdings", "target"), [(1, "20000"), (MANY_HOLDINGS, "20000"), (MANY_HOLDINGS, "0")]
)
async def test_longevity_on_thirty_years_takes_under_one_second(holdings: int, target: str) -> None:
    use_case = _cold(*_portfolio_of(holdings))

    projection, seconds = await time_call(
        lambda: use_case(Money(Decimal(target), EUR)), P1_BUDGET_SECONDS
    )
    report(
        f"P1 longevity, {holdings} holdings, 30 years, 10,000 paths, 600 months, target {target}",
        seconds,
        P1_BUDGET_SECONDS,
    )

    _assert_simulated(projection)
    assert seconds < P1_BUDGET_SECONDS, f"longevity took {seconds:.3f} s"


def _assert_simulated(projection: LongevityProjection) -> None:
    assert projection.status is LongevityStatus.OK
    assert projection.result is not None
    assert projection.history_start is not None
    assert projection.history_start <= date(1996, 1, 5)


async def test_live_projection_with_longevity_takes_under_one_second() -> None:
    use_case = _cold(*_portfolio_of(MANY_HOLDINGS))

    projection_timing = await time_projection(fake_daily_series(), MAX_PERIOD, LONGEST_WINDOW)
    projection, longevity_seconds = await time_call(
        lambda: use_case(Money(Decimal(20000), EUR)), P1_BUDGET_SECONDS
    )
    seconds = projection_timing.best_seconds + longevity_seconds
    report("P1 projection (Max, 5-year window) plus longevity", seconds, P1_BUDGET_SECONDS)

    _assert_simulated(projection)
    assert seconds < P1_BUDGET_SECONDS, (
        f"projection {projection_timing.best_seconds:.3f} s plus longevity "
        f"{longevity_seconds:.3f} s"
    )


# --- the real store -----------------------------------------------------------------------

WARM_BUDGET_SECONDS = 0.25
"""A cache hit reads only the history stamps and the holdings: well under the cold budget."""


@pytest.fixture
async def marketdata_engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(migrated_url)
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE marketdata.price_daily"))
    yield engine
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE marketdata.price_daily"))
    await engine.dispose()


@pytest.fixture
async def real_store(marketdata_engine: AsyncEngine) -> tuple[FakePortfolio, SqlMarketdataApi]:
    """25 held ETFs of 100 shares, each with its own 30-year series stored in Postgres."""
    factory = async_sessionmaker(marketdata_engine, expire_on_commit=False)
    portfolio = FakePortfolio()
    async with factory() as session, session.begin():
        for n in range(MANY_HOLDINGS):
            s = symbol(0x100 + n)
            series = fake_daily_series(seed=8 + n)
            bars = [
                PriceBar(d, Decimal(f"{c:.4f}"))
                for d, c in zip(series.dates, series.closes, strict=True)
            ]
            await SqlPriceStore(session).upsert(s, bars)
            portfolio.rows.append(holding(s, "100", None))
    return portfolio, SqlMarketdataApi(factory, _CLOCK)


class _CountingCache(InProcessLongevityCache):
    def __init__(self, *, always_miss: bool) -> None:
        super().__init__()
        self._always_miss = always_miss

    def get(self, key: LongevityKey) -> LongevityProjection | None:
        return None if self._always_miss else super().get(key)


def _on_real_store(
    real_store: tuple[FakePortfolio, SqlMarketdataApi], cache: InProcessLongevityCache
) -> ProjectLongevity:
    portfolio, marketdata = real_store
    return project_longevity(
        FakeYears(), portfolio, marketdata, FakeValuation(), _CLOCK, cache, COMPUTE
    )


async def test_real_store_longevity_on_25_etfs_takes_under_one_second(
    real_store: tuple[FakePortfolio, SqlMarketdataApi],
) -> None:
    use_case = _on_real_store(real_store, _CountingCache(always_miss=True))

    projection, seconds = await time_call(
        lambda: use_case(Money(Decimal(20000), EUR)), P1_BUDGET_SECONDS
    )
    report("P1 longevity, real store, 25 ETFs, Max, target 20000", seconds, P1_BUDGET_SECONDS)

    _assert_simulated(projection)
    assert seconds < P1_BUDGET_SECONDS, f"longevity took {seconds:.3f} s"


async def test_real_store_warm_cache_skips_the_history_read(
    real_store: tuple[FakePortfolio, SqlMarketdataApi],
) -> None:
    use_case = _on_real_store(real_store, _CountingCache(always_miss=False))
    target = Money(Decimal(20000), EUR)
    first = await use_case(target)

    warm, seconds = await time_call(lambda: use_case(target), WARM_BUDGET_SECONDS)
    report("P1 longevity, real store, warm cache", seconds, WARM_BUDGET_SECONDS)

    assert warm == first
    assert seconds < WARM_BUDGET_SECONDS, f"a cache hit took {seconds:.3f} s"

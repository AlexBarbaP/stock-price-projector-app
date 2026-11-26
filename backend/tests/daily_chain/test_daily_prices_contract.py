"""What spec 12 relies on from spec 03: `DailyPricesUpdated` and the batch reads (contract seam)."""

from app.shared_kernel.date_range import DateRange
from tests.support.daily_chain import FRIDAY, MON, TUE, WED, DailyChain
from tests.support.n_plus_one import query_budget


async def test_a_catch_up_over_three_days_publishes_three_events_oldest_first(
    daily_chain: DailyChain,
) -> None:
    ids = await daily_chain.seed_symbols(2)
    daily_chain.provider_history(FRIDAY, WED)

    await daily_chain.run_job()

    received = daily_chain.received
    assert [e.trading_day for e in received] == [MON, TUE, WED]
    assert [e.is_latest for e in received] == [False, False, True]
    assert all(set(e.symbol_ids) == {i.value for i in ids} for e in received)
    assert len({e.job_run_id for e in received}) == 3


async def test_a_rerun_of_a_recorded_trading_day_publishes_nothing(
    daily_chain: DailyChain,
) -> None:
    await daily_chain.seed_symbols(1)
    daily_chain.provider_history(FRIDAY, WED)
    await daily_chain.run_job()
    seen = len(daily_chain.received)

    await daily_chain.run_job()

    assert seen == 3
    assert len(daily_chain.received) == seen


async def test_a_single_due_day_is_the_latest(daily_chain: DailyChain) -> None:
    await daily_chain.seed_symbols(1, last_run_day=None)
    daily_chain.provider_history(FRIDAY, WED)

    await daily_chain.run_job()

    assert [(e.trading_day, e.is_latest) for e in daily_chain.received] == [(WED, True)]


async def test_symbol_summaries_run_one_query_for_any_number_of_symbols(
    daily_chain: DailyChain,
) -> None:
    ids = await daily_chain.seed_symbols(5)
    log = daily_chain.statements()

    with query_budget():
        found = await daily_chain.marketdata.symbol_summaries(ids)

    assert set(found) == set(ids)
    assert log.count("from marketdata.symbol") == 1


async def test_adjusted_close_series_batch_runs_one_query_for_any_number_of_symbols(
    daily_chain: DailyChain,
) -> None:
    ids = await daily_chain.seed_symbols(5)
    log = daily_chain.statements()

    with query_budget():
        batch = await daily_chain.marketdata.adjusted_close_series_batch(
            ids, DateRange(FRIDAY, WED)
        )

    assert set(batch) == set(ids)
    assert log.count("from marketdata.price_daily") == 1

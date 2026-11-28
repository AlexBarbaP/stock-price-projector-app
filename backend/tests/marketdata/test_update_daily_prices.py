"""UpdateDailyPrices against in-memory fakes (use-case seam)."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from structlog.testing import capture_logs

from app.marketdata.application.api import DailyPricesUpdated, PricesUpdated, PriceUpdateFailed
from app.marketdata.application.commands.backfill_price_history import (
    BackfillPriceHistory,
    InFlightBackfills,
)
from app.marketdata.application.commands.update_daily_prices import UpdateDailyPrices
from app.marketdata.application.errors import ProviderError, ProviderUnavailableError
from app.marketdata.domain.job_run import JOB_DAILY_PRICES, JobRun, JobRunStatus
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.settings import MarketDataSettings
from app.marketdata.domain.symbol import BackfillState, Symbol
from app.marketdata.domain.trading_calendar import TradingCalendar
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.ports.events import DomainEvent
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import (
    EUR,
    FAKE_ISIN,
    OTHER_FAKE_ISIN,
    FakeMarketDataProvider,
    InMemoryDailyUnits,
    InMemoryJobRuns,
    InMemoryPrices,
    InMemorySettings,
    InMemorySymbols,
    InMemoryUnits,
    RecordingPublisher,
    budget_exhausted,
)

# Wednesday 2026-11-25 21:00 in Amsterdam: the 18:30 job time has passed.
WEDNESDAY_EVENING = datetime(2026, 11, 25, 20, 0, tzinfo=UTC)
FIRST = SymbolId(UUID(int=101))
SECOND = SymbolId(UUID(int=102))
THURSDAY = date(2026, 11, 19)
FRIDAY = date(2026, 11, 20)
MON, TUE, WED = date(2026, 11, 23), date(2026, 11, 24), date(2026, 11, 25)


def _bar(day: date, close: str = "50.1234") -> PriceBar:
    return PriceBar(day, Decimal(close))


def _symbol(symbol_id: SymbolId, ticker: str, state: BackfillState = BackfillState.COMPLETE):
    isin = FAKE_ISIN if symbol_id == FIRST else OTHER_FAKE_ISIN
    return Symbol(symbol_id, ISIN(isin), "XETR", ticker, f"Fund {ticker}", EUR, None, state)


class _World:
    def __init__(self, provider: FakeMarketDataProvider, now: datetime = WEDNESDAY_EVENING):
        self.symbols = InMemorySymbols()
        self.prices = InMemoryPrices()
        self.job_runs = InMemoryJobRuns()
        self.settings = InMemorySettings(MarketDataSettings(15, time(18, 30)))
        self.publisher = RecordingPublisher()
        self.provider = provider
        self.clock = FixedClock(now)
        ids = SequentialIdGenerator()
        self.units = InMemoryDailyUnits(
            self.symbols, self.prices, self.job_runs, self.settings, self.publisher
        )
        backfill = BackfillPriceHistory(
            provider,
            InMemoryUnits(self.symbols, self.prices, self.publisher, self.settings),
            self.clock,
            ids,
            TradingCalendar(),
            InFlightBackfills(),
        )
        self.update = UpdateDailyPrices(
            provider, self.units, backfill, self.clock, ids, TradingCalendar()
        )

    async def with_stored(self, symbol_id: SymbolId, ticker: str, last_day: date) -> _World:
        await self.symbols.add(_symbol(symbol_id, ticker))
        self.prices.rows[(symbol_id, last_day)] = Decimal("49.0000")
        return self

    async def with_success_on(self, day: date) -> _World:
        at = self.clock.now()
        await self.job_runs.add(
            JobRun(UUID(int=900), JOB_DAILY_PRICES, day, JobRunStatus.SUCCEEDED, at, at, 0, 0, 0)
        )
        return self

    def of[E: DomainEvent](self, kind: type[E]) -> list[E]:
        return [e for e in self.publisher.events if isinstance(e, kind)]


async def test_a_catch_up_of_three_days_publishes_oldest_first_with_one_call_per_symbol():
    history = [_bar(d) for d in (MON, TUE, WED)]
    world = _World(FakeMarketDataProvider(history=history))
    await world.with_stored(FIRST, "FAKE.DE", FRIDAY)
    await world.with_stored(SECOND, "OTHER.DE", FRIDAY)
    await world.with_success_on(FRIDAY)

    await world.update()

    daily = world.of(DailyPricesUpdated)
    assert [e.trading_day for e in daily] == [MON, TUE, WED]
    assert [e.is_latest for e in daily] == [False, False, True]
    assert all(set(e.symbol_ids) == {FIRST.value, SECOND.value} for e in daily)
    assert sorted(world.provider.history_requests) == [
        ("FAKE.DE", date(2026, 11, 21)),
        ("OTHER.DE", date(2026, 11, 21)),
    ]
    assert len(world.of(PricesUpdated)) == 6
    assert {e.trading_day for e in world.of(PricesUpdated)} == {MON, TUE, WED}
    assert [r.trading_day for r in world.job_runs.runs[1:]] == [MON, TUE, WED]
    assert len({e.job_run_id for e in daily}) == 3
    assert world.prices.upsert_many_calls == 1


async def test_prices_updated_carries_the_trading_day_and_last_price_date():
    world = _World(FakeMarketDataProvider(history=[_bar(WED)]))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    [event] = world.of(PricesUpdated)
    assert (event.symbol_id, event.trading_day, event.last_price_date) == (FIRST.value, WED, WED)


async def test_the_daily_run_stores_a_quoted_close_for_each_new_day():
    history = [
        PriceBar(MON, Decimal("50.1000"), Decimal("51.1000")),
        PriceBar(TUE, Decimal("50.2000"), Decimal("51.2000")),
    ]
    world = _World(FakeMarketDataProvider(history=history))
    await world.with_stored(FIRST, "FAKE.DE", FRIDAY)
    await world.with_success_on(FRIDAY)

    await world.update()

    assert world.prices.quoted == {
        (FIRST, MON): Decimal("51.1000"),
        (FIRST, TUE): Decimal("51.2000"),
    }
    assert world.prices.rows[(FIRST, MON)] == Decimal("50.1000")


async def test_a_succeeded_day_is_skipped_across_restarts():
    world = _World(FakeMarketDataProvider(history=[_bar(WED)]))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)
    await world.update()
    events, runs = list(world.publisher.events), len(world.job_runs.runs)
    calls = len(world.provider.history_requests)

    await world.update()

    assert world.publisher.events == events
    assert len(world.job_runs.runs) == runs
    assert len(world.provider.history_requests) == calls


async def test_a_failed_run_is_retried_at_the_next_start():
    provider = FakeMarketDataProvider(
        history=[_bar(WED)], history_error=ProviderUnavailableError("down")
    )
    world = _World(provider)
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    [failed_run] = world.job_runs.runs[1:]
    assert failed_run.status is JobRunStatus.FAILED
    [failure] = world.of(PriceUpdateFailed)
    assert (failure.scope, failure.symbol_ids) == ("job_run", [FIRST.value])
    assert failure.reason == "provider_unavailable" and failure.data_as_of == TUE
    assert world.of(DailyPricesUpdated) == []

    provider.clear_history_error()
    await world.update()

    assert world.job_runs.runs[-1].status is JobRunStatus.SUCCEEDED
    assert [e.trading_day for e in world.of(DailyPricesUpdated)] == [WED]


async def test_a_partial_failure_still_succeeds_and_the_failed_symbol_catches_up_next_run():
    provider = FakeMarketDataProvider(history=[_bar(WED), _bar(date(2026, 11, 26))])
    provider.fail_ticker("OTHER.DE", ProviderError("bad symbol"))
    world = _World(provider)
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_stored(SECOND, "OTHER.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    run = world.job_runs.runs[-1]
    assert (run.status, run.symbols_updated, run.symbols_failed, run.provider_calls) == (
        JobRunStatus.SUCCEEDED,
        1,
        1,
        2,
    )
    [daily] = world.of(DailyPricesUpdated)
    assert daily.symbol_ids == [FIRST.value]
    [failure] = world.of(PriceUpdateFailed)
    assert failure.symbol_ids == [SECOND.value] and failure.reason == "provider_error"

    provider.clear_ticker_failures()
    world.clock.advance(timedelta(days=1))
    await world.update()

    thursday = world.of(DailyPricesUpdated)[-1]
    assert thursday.trading_day == date(2026, 11, 26)
    assert set(thursday.symbol_ids) == {FIRST.value, SECOND.value}
    assert (SECOND, WED) in world.prices.rows
    # Thursday's bar was not stored on Wednesday, so FIRST is fetched again, from Thursday.
    assert ("FAKE.DE", date(2026, 11, 26)) in world.provider.history_requests


async def test_a_weekday_with_no_bar_is_skipped_without_error():
    world = _World(FakeMarketDataProvider(history=[]))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    run = world.job_runs.runs[-1]
    assert run.status is JobRunStatus.SUCCEEDED and run.symbols_updated == 0
    [daily] = world.publisher.events
    assert isinstance(daily, DailyPricesUpdated)
    assert (daily.trading_day, daily.symbol_ids, daily.is_latest) == (WED, [], True)


async def test_a_catch_up_whose_newest_day_has_no_bar_still_ends_with_an_is_latest_event():
    world = _World(FakeMarketDataProvider(history=[_bar(MON), _bar(TUE)]))
    await world.with_stored(FIRST, "FAKE.DE", FRIDAY)
    await world.with_success_on(FRIDAY)

    await world.update()

    daily = world.of(DailyPricesUpdated)
    assert [e.trading_day for e in daily] == [MON, TUE, WED]
    assert [e.is_latest for e in daily] == [False, False, True]
    assert daily[-1].symbol_ids == []
    assert daily[0].symbol_ids == [FIRST.value]


async def test_a_provider_outage_stops_further_calls_and_fails_the_remaining_symbols():
    world = _World(FakeMarketDataProvider(history_error=ProviderUnavailableError("down")))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_stored(SECOND, "OTHER.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    assert len(world.provider.history_requests) == 1
    [failure] = world.of(PriceUpdateFailed)
    assert set(failure.symbol_ids) == {FIRST.value, SECOND.value}


async def test_no_provider_call_happens_inside_an_open_scope():
    world = _World(FakeMarketDataProvider(history=[_bar(WED)]))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)
    seen: list[int] = []

    async def during_history() -> None:
        seen.append(world.units.open_scopes)

    world.provider.set_during_history(during_history)
    await world.update()

    assert seen == [0]


async def test_unfinished_backfills_are_resumed():
    provider = FakeMarketDataProvider(history=[_bar(date(2020, 1, 2)), _bar(WED)])
    world = _World(provider)
    await world.symbols.add(_symbol(FIRST, "FAKE.DE", BackfillState.PENDING))
    await world.symbols.add(_symbol(SECOND, "OTHER.DE", BackfillState.FAILED))

    await world.update()

    assert {s.backfill_state for s in world.symbols.stored.values()} == {BackfillState.COMPLETE}
    assert (FIRST, date(2020, 1, 2)) in world.prices.rows


async def test_the_run_logs_duration_counts_and_provider_calls_but_no_price():
    world = _World(FakeMarketDataProvider(history=[_bar(WED, "77.7777")]))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)

    async def slow() -> None:
        world.clock.advance(timedelta(seconds=3))

    world.provider.set_during_history(slow)
    with capture_logs() as logs:
        await world.update()

    [entry] = [line for line in logs if line["event"] == "daily_prices_run"]
    assert entry["trading_day"] == "2026-11-25"
    assert entry["symbols_updated"] == 1 and entry["symbols_failed"] == 0
    assert entry["provider_calls"] == 1 and entry["duration_ms"] == 3000
    assert entry["status"] == "succeeded"
    assert "77.7777" not in str(logs) and "49.0000" not in str(logs)


THU = date(2026, 11, 26)
THURSDAY_MORNING = datetime(2026, 11, 26, 9, 0, tzinfo=UTC)
THURSDAY_EVENING = datetime(2026, 11, 26, 20, 0, tzinfo=UTC)


async def test_a_bar_for_a_day_that_is_not_due_yet_is_not_stored_and_is_fetched_again():
    world = _World(
        FakeMarketDataProvider(history=[_bar(WED), _bar(THU, "60.0000")]), THURSDAY_MORNING
    )
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    assert (FIRST, WED) in world.prices.rows and (FIRST, THU) not in world.prices.rows

    world.clock.advance(THURSDAY_EVENING - THURSDAY_MORNING)
    await world.update()

    assert world.prices.rows[(FIRST, THU)] == Decimal("60.0000")
    assert [d for _, d in world.provider.history_requests] == [WED, THU]
    assert [e.trading_day for e in world.of(DailyPricesUpdated)] == [WED, THU]


async def test_a_symbol_already_current_gets_no_provider_call():
    world = _World(FakeMarketDataProvider(history=[_bar(WED)]))
    await world.with_stored(FIRST, "FAKE.DE", WED)
    await world.with_stored(SECOND, "OTHER.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    assert world.provider.history_requests == [("OTHER.DE", WED)]
    [daily] = world.of(DailyPricesUpdated)
    assert set(daily.symbol_ids) == {FIRST.value, SECOND.value}


async def test_a_symbol_removed_during_the_fetch_gets_no_rows_and_no_events():
    world = _World(FakeMarketDataProvider(history=[_bar(WED)]))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_stored(SECOND, "OTHER.DE", TUE)
    await world.with_success_on(TUE)

    async def remove_first() -> None:
        world.symbols.stored.pop(FIRST, None)

    world.provider.set_during_history(remove_first)
    await world.update()

    assert (FIRST, WED) not in world.prices.rows and (SECOND, WED) in world.prices.rows
    assert [e.symbol_id for e in world.of(PricesUpdated)] == [SECOND.value]
    [daily] = world.of(DailyPricesUpdated)
    assert daily.symbol_ids == [SECOND.value]


async def test_a_day_another_run_already_succeeded_publishes_nothing():
    world = _World(FakeMarketDataProvider(history=[_bar(WED)]))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)

    async def other_run_wins() -> None:
        await world.with_success_on(WED)

    world.provider.set_during_history(other_run_wins)
    await world.update()

    assert world.publisher.events == []
    assert [r.trading_day for r in world.job_runs.runs] == [TUE, WED]


async def test_an_exhausted_budget_fails_the_symbols():
    world = _World(FakeMarketDataProvider(history_error=budget_exhausted()))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_stored(SECOND, "OTHER.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    [failed_run] = world.job_runs.runs[1:]
    assert failed_run.status is JobRunStatus.FAILED
    assert failed_run.symbols_failed == 2
    [failure] = world.of(PriceUpdateFailed)
    assert failure.reason == "budget_exhausted" and failure.data_as_of == TUE


async def test_resumed_backfills_are_counted_in_the_run_provider_calls():
    provider = FakeMarketDataProvider(history=[_bar(date(2020, 1, 2)), _bar(WED)])
    world = _World(provider)
    await world.symbols.add(_symbol(FIRST, "FAKE.DE", BackfillState.PENDING))
    await world.with_stored(SECOND, "OTHER.DE", TUE)

    await world.update()

    [run] = world.job_runs.runs
    # One backfill plus one fetch for the Symbol that was already complete.
    assert run.provider_calls == 2


async def test_a_symbol_whose_backfill_failed_is_not_fetched_in_full_by_the_run():
    provider = FakeMarketDataProvider(history=[_bar(WED)])
    provider.fail_ticker("FAKE.DE", ProviderError("bad symbol"))
    world = _World(provider)
    await world.symbols.add(_symbol(FIRST, "FAKE.DE", BackfillState.PENDING))
    await world.with_stored(SECOND, "OTHER.DE", TUE)
    await world.with_success_on(TUE)

    await world.update()

    # Once for its backfill; the run's fetch skips it and only asks for the complete Symbol.
    assert [t for t, _ in world.provider.history_requests] == ["FAKE.DE", "OTHER.DE"]
    [run] = world.job_runs.runs[1:]
    assert (run.symbols_updated, run.symbols_failed) == (1, 0)


async def test_a_catch_up_announces_a_fetch_failure_once_not_for_every_day():
    provider = FakeMarketDataProvider(history=[_bar(d) for d in (MON, TUE, WED)])
    provider.fail_ticker("OTHER.DE", ProviderError("bad symbol"))
    world = _World(provider)
    await world.with_stored(FIRST, "FAKE.DE", FRIDAY)
    await world.with_stored(SECOND, "OTHER.DE", FRIDAY)
    await world.with_success_on(FRIDAY)

    await world.update()

    assert [e.trading_day for e in world.of(DailyPricesUpdated)] == [MON, TUE, WED]
    [failure] = world.of(PriceUpdateFailed)
    assert failure.symbol_ids == [SECOND.value]


async def test_the_refusal_reason_is_kept_in_the_log_at_the_catch_site():
    world = _World(FakeMarketDataProvider(history_error=budget_exhausted()))
    await world.with_stored(FIRST, "FAKE.DE", TUE)
    await world.with_success_on(TUE)

    with capture_logs() as logs:
        await world.update()

    [entry] = [line for line in logs if line["event"] == "daily_prices_provider_unavailable"]
    assert entry["refusal"] == "budget_exhausted"

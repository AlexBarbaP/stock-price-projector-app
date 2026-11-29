"""BackfillPriceHistory against in-memory fakes (use-case seam)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest

from app.marketdata.application.api import PricesUpdated, PriceUpdateFailed
from app.marketdata.application.commands.backfill_price_history import (
    BackfillPriceHistory,
    InFlightBackfills,
)
from app.marketdata.application.errors import (
    ProviderError,
    ProviderUnavailableError,
    UnavailableReason,
)
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.symbol import BackfillState, Symbol
from app.marketdata.domain.trading_calendar import TradingCalendar
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import (
    EUR,
    FAKE_ISIN,
    FakeMarketDataProvider,
    InMemoryPrices,
    InMemorySymbols,
    InMemoryUnits,
    RecordingPublisher,
    budget_exhausted,
)

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)
SYMBOL_ID = SymbolId(UUID(int=1))
HISTORY = [
    PriceBar(date(2010, 5, 3), Decimal("10.0000")),
    PriceBar(date(2010, 5, 4), Decimal("10.5000")),
    PriceBar(date(2026, 11, 20), Decimal("42.1234")),
]


def _symbol() -> Symbol:
    return Symbol(SYMBOL_ID, ISIN(FAKE_ISIN), "XETR", "FAKE.DE", "Fake World Fund", EUR)


class _World:
    def __init__(self, provider: FakeMarketDataProvider) -> None:
        self.symbols = InMemorySymbols()
        self.prices = InMemoryPrices()
        self.publisher = RecordingPublisher()
        self.provider = provider
        self.units = InMemoryUnits(self.symbols, self.prices, self.publisher)
        self.backfill = BackfillPriceHistory(
            provider,
            self.units,
            FixedClock(AT),
            SequentialIdGenerator(),
            TradingCalendar(),
            InFlightBackfills(),
        )

    async def with_symbol(self) -> _World:
        await self.symbols.add(_symbol())
        return self


async def test_a_backfill_stores_the_full_history_and_completes():
    world = await _World(FakeMarketDataProvider(history=HISTORY)).with_symbol()

    await world.backfill(SYMBOL_ID)

    symbol = world.symbols.stored[SYMBOL_ID]
    assert symbol.backfill_state is BackfillState.COMPLETE
    assert symbol.first_trading_date == date(2010, 5, 3)
    assert symbol.backfill_finished_at == AT
    assert {day: close for (_, day), close in world.prices.rows.items()} == {
        bar.day: bar.adjusted_close for bar in HISTORY
    }
    [(ticker, from_day)] = world.provider.history_requests
    assert ticker == "FAKE.DE" and from_day <= date(1990, 1, 1)


async def test_the_backfilling_state_is_committed_before_the_provider_is_called():
    seen: list[BackfillState] = []

    async def peek() -> None:
        seen.append(world.symbols.stored[SYMBOL_ID].backfill_state)

    world = _World(FakeMarketDataProvider(history=HISTORY, during_history=peek))
    await world.with_symbol()

    await world.backfill(SYMBOL_ID)

    assert seen == [BackfillState.BACKFILLING]
    assert world.symbols.stored[SYMBOL_ID].backfill_state is BackfillState.COMPLETE


@pytest.mark.parametrize(
    "provider_kwargs",
    [
        {"history": HISTORY},
        {"history": []},
        {"history_error": ProviderError("bad response")},
    ],
)
async def test_a_symbol_removed_during_the_provider_call_leaves_no_prices_and_no_event(
    provider_kwargs: dict[str, Any],
):
    async def remove() -> None:
        await world.symbols.delete(SYMBOL_ID)

    world = _World(FakeMarketDataProvider(during_history=remove, **provider_kwargs))
    await world.with_symbol()

    await world.backfill(SYMBOL_ID)

    assert world.symbols.stored == {}
    assert world.prices.rows == {}
    assert world.publisher.events == []


async def test_a_completed_backfill_publishes_prices_updated_with_the_last_price_date():
    world = await _World(FakeMarketDataProvider(history=HISTORY)).with_symbol()

    await world.backfill(SYMBOL_ID)

    [event] = world.publisher.events
    assert isinstance(event, PricesUpdated)
    assert event.symbol_id == SYMBOL_ID.value
    assert event.last_price_date == date(2026, 11, 20)


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (ProviderError("bad response"), "provider_error"),
        (ProviderUnavailableError("down"), "provider_unavailable"),
    ],
)
async def test_a_provider_error_fails_the_backfill_and_publishes_price_update_failed(
    error: Exception, reason: str
):
    world = await _World(FakeMarketDataProvider(history_error=error)).with_symbol()

    await world.backfill(SYMBOL_ID)

    assert world.symbols.stored[SYMBOL_ID].backfill_state is BackfillState.FAILED
    assert world.prices.rows == {}
    [event] = world.publisher.events
    assert isinstance(event, PriceUpdateFailed)
    assert (event.scope, event.symbol_ids, event.reason) == ("backfill", [SYMBOL_ID.value], reason)


async def test_an_empty_history_fails_the_backfill():
    world = await _World(FakeMarketDataProvider(history=[])).with_symbol()

    await world.backfill(SYMBOL_ID)

    assert world.symbols.stored[SYMBOL_ID].backfill_state is BackfillState.FAILED
    [event] = world.publisher.events
    assert isinstance(event, PriceUpdateFailed) and event.reason == "no_history"


async def test_a_second_backfill_stores_no_duplicates():
    world = await _World(FakeMarketDataProvider(history=HISTORY)).with_symbol()

    await world.backfill(SYMBOL_ID)
    await world.backfill(SYMBOL_ID)

    assert len(world.prices.rows) == len(HISTORY)
    assert world.symbols.stored[SYMBOL_ID].backfill_state is BackfillState.COMPLETE


async def test_a_failed_backfill_can_be_retried_to_completion():
    failing = FakeMarketDataProvider(history_error=ProviderError("x"))
    world = await _World(failing).with_symbol()
    await world.backfill(SYMBOL_ID)

    retry = BackfillPriceHistory(
        FakeMarketDataProvider(history=HISTORY),
        world.units,
        FixedClock(AT),
        SequentialIdGenerator(),
        TradingCalendar(),
        InFlightBackfills(),
    )
    await retry(SYMBOL_ID)

    assert world.symbols.stored[SYMBOL_ID].backfill_state is BackfillState.COMPLETE


async def test_a_symbol_removed_while_queued_is_skipped():
    world = _World(FakeMarketDataProvider(history=HISTORY))

    await world.backfill(SYMBOL_ID)

    assert world.provider.history_requests == []
    assert world.publisher.events == []


async def test_a_backfill_during_trading_hours_stores_no_bar_for_the_unfinished_day():
    # Wednesday 11:00 Amsterdam: the 18:30 job has not run, so Tuesday is the newest due day.
    during_session = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)
    history = [
        PriceBar(date(2026, 11, 23), Decimal("41.0000")),
        PriceBar(date(2026, 11, 24), Decimal("42.0000")),
        PriceBar(date(2026, 11, 25), Decimal("43.5000")),
    ]
    world = await _World(FakeMarketDataProvider(history=history)).with_symbol()
    world.backfill = BackfillPriceHistory(
        world.provider,
        world.units,
        FixedClock(during_session),
        SequentialIdGenerator(),
        TradingCalendar(),
        InFlightBackfills(),
    )

    await world.backfill(SYMBOL_ID)

    assert sorted(day for (_, day) in world.prices.rows) == [date(2026, 11, 23), date(2026, 11, 24)]
    [event] = world.publisher.events
    assert isinstance(event, PricesUpdated)
    assert event.last_price_date == date(2026, 11, 24)


async def test_a_listing_with_only_the_unfinished_day_fails_with_no_history():
    during_session = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)
    history = [PriceBar(date(2026, 11, 25), Decimal("43.5000"))]
    world = await _World(FakeMarketDataProvider(history=history)).with_symbol()
    world.backfill = BackfillPriceHistory(
        world.provider,
        world.units,
        FixedClock(during_session),
        SequentialIdGenerator(),
        TradingCalendar(),
        InFlightBackfills(),
    )

    await world.backfill(SYMBOL_ID)

    assert world.symbols.stored[SYMBOL_ID].backfill_state is BackfillState.FAILED
    assert not world.prices.rows
    [event] = world.publisher.events
    assert isinstance(event, PriceUpdateFailed) and event.reason == "no_history"


async def test_a_second_backfill_of_a_symbol_already_running_skips():
    inner: list[int] = []

    async def start_another() -> None:
        inner.append(await world.backfill(SYMBOL_ID))

    world = _World(FakeMarketDataProvider(history=HISTORY, during_history=start_another))
    await world.with_symbol()

    await world.backfill(SYMBOL_ID)

    assert len(world.provider.history_requests) == 1
    assert world.symbols.stored[SYMBOL_ID].backfill_state is BackfillState.COMPLETE


async def test_a_failed_backfill_can_run_again_after_the_first_finished():
    world = await _World(FakeMarketDataProvider(history_error=ProviderError("x"))).with_symbol()

    assert await world.backfill(SYMBOL_ID) == 1
    assert await world.backfill(SYMBOL_ID) == 1

    assert len(world.provider.history_requests) == 2


async def test_a_redelivered_symbol_added_does_not_backfill_a_complete_symbol_again():
    world = await _World(FakeMarketDataProvider(history=HISTORY)).with_symbol()
    assert await world.backfill(SYMBOL_ID) == 1
    events = len(world.publisher.events)

    assert await world.backfill(SYMBOL_ID) == 0

    assert len(world.provider.history_requests) == 1
    assert len(world.publisher.events) == events


async def test_a_backfill_that_skips_makes_no_provider_call():
    world = _World(FakeMarketDataProvider(history=HISTORY))

    assert await world.backfill(SYMBOL_ID) == 0  # the Symbol is not there


async def test_an_exhausted_budget_fails_the_backfill():
    world = await _World(FakeMarketDataProvider(history_error=budget_exhausted())).with_symbol()

    await world.backfill(SYMBOL_ID)

    assert world.symbols.stored[SYMBOL_ID].backfill_state is BackfillState.FAILED
    [event] = world.publisher.events
    assert isinstance(event, PriceUpdateFailed) and event.reason == "budget_exhausted"


async def test_an_open_breaker_fails_the_backfill_with_its_own_reason():
    error = ProviderUnavailableError("open", reason=UnavailableReason.CIRCUIT_OPEN)
    world = await _World(FakeMarketDataProvider(history_error=error)).with_symbol()

    await world.backfill(SYMBOL_ID)

    [event] = world.publisher.events
    assert isinstance(event, PriceUpdateFailed) and event.reason == "circuit_open"

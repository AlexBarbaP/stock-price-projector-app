"""Seam 1 of spec 12 ticket 06: the whole chain from spec 03's daily job (fake provider) through
valuation, withdrawal and notifications, on the migrated database with the dispatcher drained.

History runs to Monday 2026-11-23, and every Symbol's label is announced silently as of that
day. The fake provider then serves each Symbol the same gentle trend as the seeded history
(on price), multiplied by 1.2 on the days a Symbol is told to jump (overpriced).
"""

import math
from collections.abc import AsyncIterator, Iterable, Mapping
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_FLOOR, Decimal
from typing import Any

import pytest
import structlog
from sqlalchemy import text

from app.marketdata.domain.price import PriceBar
from app.notifications.application.commands.raise_notification import RaiseNotification
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.api import SellWindow
from app.withdrawal.adapters.inbound.events import subscriptions as withdrawal_subscriptions
from tests.daily_chain.test_label_change_alert import HISTORY_START, ChainUnderTest
from tests.marketdata.fakes import FakeMarketDataProvider
from tests.support.daily_chain import MON, DailyChain
from tests.withdrawal.fakes import FakeMarketdata, FakePortfolio, FakeValuation, holding
from tests.withdrawal.fakes import valuation as window_valuation

NOV_24, NOV_25, NOV_26 = date(2026, 11, 24), date(2026, 11, 25), date(2026, 11, 26)
NOV_27, NOV_30, DEC_1, DEC_2 = (
    date(d.year, d.month, d.day)
    for d in (
        datetime(2026, 11, 27),
        datetime(2026, 11, 30),
        datetime(2026, 12, 1),
        datetime(2026, 12, 2),
    )
)
WED_EVENING = datetime(2026, 11, 25, 20, 0, tzinfo=UTC)
DEC_2_EVENING = datetime(2026, 12, 2, 20, 0, tzinfo=UTC)
JUMP = Decimal("1.2")
DIP = Decimal("0.8")


def calm(day: date) -> Decimal:
    """Monday's seeded close, a hair higher each day (a gentler climb than the history's own
    trend, which turns every Symbol overpriced within a week): stays on price."""
    n = (MON - HISTORY_START).days
    monday = Decimal(f"{100 + 0.02 * n + 0.5 * math.sin(n / 7.0):.4f}")
    return (monday * Decimal("1.00005") ** (day - MON).days).quantize(Decimal("0.0001"))


class TickerProvider(FakeMarketDataProvider):
    """A fake provider whose bars differ per ticker: the trend, jumped on the given days."""

    def __init__(
        self,
        jumps: Mapping[str, Iterable[date]],
        first: date,
        last: date,
        dips: Mapping[str, Iterable[date]] | None = None,
    ) -> None:
        super().__init__()
        self._jumps = {t: set(days) for t, days in jumps.items()}
        self._dips = {t: set(days) for t, days in (dips or {}).items()}
        self._first, self._last = first, last

    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
        bars: list[PriceBar] = []
        day = max(from_day, self._first)
        while day <= self._last:
            if day.weekday() < 5:
                factor = Decimal(1)
                if day in self._jumps.get(ticker, ()):
                    factor = JUMP
                elif day in self._dips.get(ticker, ()):
                    factor = DIP
                bars.append(PriceBar(day, (calm(day) * factor).quantize(Decimal("0.0001"))))
            day += timedelta(days=1)
        return bars


def ticker(symbol_id: SymbolId) -> str:
    return f"FAKE{symbol_id.value.int}.DE"


_REDELIVER = {
    schema: text(f"UPDATE {schema}.outbox_delivery SET status = 'pending', attempts = 0")  # noqa: S608
    for schema in ("marketdata", "valuation", "withdrawal", "notifications")
}


class Whole:
    """Three Symbols (the third held, with a EUR 50.00 limit), a 12000 target for 2026 and the
    labels announced as of Monday."""

    def __init__(self, daily_chain: DailyChain, ids: list[SymbolId]) -> None:
        self.chain = daily_chain
        self.ids = ids
        self.held = ids[2]
        self.prices = FakeMarketdata()

    @classmethod
    async def build(cls, daily_chain: DailyChain, *, real_reads: bool = False) -> Whole:
        labels = ChainUnderTest(daily_chain)
        ids = await labels.symbols(3, last=MON)
        for symbol_id, name in zip(ids, ("Spike Fund", "Late Fund", "Held Fund"), strict=True):
            await labels.name(symbol_id, name)
        await daily_chain.record_run(MON)
        state = daily_chain.app.state
        whole = cls(daily_chain, ids)
        state.portfolio_api = FakePortfolio(rows=[holding(whole.held, "100", "5000.00")])
        if not real_reads:  # else withdrawal reads the real valuation API and the stored closes
            state.valuation_api = FakeValuation(
                items={whole.held: window_valuation(whole.held, 40, "50")}
            )
        daily_chain.with_subscriptions(
            withdrawal_subscriptions(
                lambda: state.portfolio_api,
                lambda: state.valuation_api,
                lambda: daily_chain.marketdata if real_reads else whole.prices,
                lambda: state.longevity_cache,
                state.ids,
                lambda: None,
                state.compute,
            )
        )
        await labels.publish(labels.event(MON, ids))  # first labels, announced silently
        async with daily_chain.engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO withdrawal.withdrawal_year (year, target, dividends_count)"
                    " VALUES (2026, 12000, false)"
                )
            )
        return whole

    def provider(
        self,
        last: date,
        jumps: Mapping[int, Iterable[date]],
        dips: Mapping[int, Iterable[date]] | None = None,
    ) -> None:
        self.chain.provider = TickerProvider(
            {ticker(self.ids[i]): days for i, days in jumps.items()},
            NOV_24,
            last,
            {ticker(self.ids[i]): days for i, days in (dips or {}).items()},
        )

    def close(self, day: date, value: str) -> None:
        self.prices.closes.setdefault(self.held, {})[day] = Decimal(value)

    async def state(self) -> dict[str, Any]:
        """Everything the chain stores, without timestamps or generated IDs."""
        async with self.chain.engine.connect() as conn:

            async def rows(sql: str) -> list[tuple[Any, ...]]:
                return sorted((tuple(r) for r in await conn.execute(text(sql))), key=repr)

            return {
                "labels": await rows(
                    "SELECT b.symbol_id, b.label, b.last_price_date, a.announced_label"
                    " FROM valuation.label_board b"
                    " LEFT JOIN valuation.label_announcement a USING (symbol_id)"
                ),
                "cache": await rows(
                    "SELECT symbol_id, model, sell_window, last_price_date"
                    " FROM valuation.projection_cache"
                ),
                "plans": await rows("SELECT plan_date, trigger FROM withdrawal.plan_snapshot"),
                "announced": await rows(
                    "SELECT plan_month FROM withdrawal.plan_month_announcement"
                ),
                "notifications": await rows(
                    "SELECT kind, message, dedup_key FROM notifications.notification"
                ),
            }

    async def notifications(self, kind: str) -> list[str]:
        return [m for k, m, _ in (await self.state())["notifications"] if k == kind]

    async def forget_job_runs_after(self, day: date) -> None:
        async with self.chain.engine.begin() as conn:
            await conn.execute(
                text("DELETE FROM marketdata.job_run WHERE trading_day > :day"), {"day": day}
            )

    async def redeliver_everything(self) -> None:
        async with self.chain.engine.begin() as conn:
            for schema in ("marketdata", "valuation", "withdrawal", "notifications"):
                await conn.execute(_REDELIVER[schema])
        await self.chain.drain()


@pytest.fixture
async def whole(daily_chain: DailyChain) -> AsyncIterator[Whole]:
    yield await Whole.build(daily_chain)


async def test_a_second_run_for_the_same_trading_day_changes_nothing(whole: Whole) -> None:
    whole.provider(NOV_25, {0: [NOV_25]})
    whole.close(NOV_25, "51.0000")
    await whole.chain.run_job(WED_EVENING)
    first = await whole.state()
    kinds = {k for k, _, _ in first["notifications"]}
    assert kinds == {"valuation_label_changed", "plan_month_started", "limit_price_reached"}
    assert first["plans"] and first["cache"]
    delivered = len(whole.chain.received)

    await whole.forget_job_runs_after(MON)  # the day is run again: new job run, new event IDs
    await whole.chain.run_job(WED_EVENING)

    assert len(whole.chain.received) > delivered  # the rerun really reached the chain
    assert await whole.state() == first


async def test_redelivering_every_event_of_a_run_adds_no_notification_or_snapshot(
    whole: Whole,
) -> None:
    whole.provider(NOV_25, {0: [NOV_25]})
    whole.close(NOV_25, "51.0000")
    await whole.chain.run_job(WED_EVENING)
    first = await whole.state()
    kinds = {k for k, _, _ in first["notifications"]}
    assert kinds == {"valuation_label_changed", "plan_month_started", "limit_price_reached"}

    await whole.redeliver_everything()

    assert await whole.state() == first


async def test_a_catch_up_over_a_week_announces_only_the_net_changes(whole: Whole) -> None:
    whole.provider(
        DEC_2,
        {1: [DEC_1, DEC_2]},  # flips late and stays
        # A one-day dip (no new record high): underpriced on the 25th, back on price after.
        dips={0: [NOV_25]},
    )
    whole.close(NOV_25, "51.0000")  # the held fund touches its limit on an early day only
    whole.close(DEC_2, "45.0000")

    await whole.chain.run_job(DEC_2_EVENING)

    assert [e.trading_day for e in whole.chain.received if e.trading_day > MON] == [
        NOV_24,
        NOV_25,
        NOV_26,
        NOV_27,
        NOV_30,
        DEC_1,
        DEC_2,
    ]
    # The dip flipped the label and back within the gap: net no change, nothing is told. Only
    # the late flip is announced, once; the held fund is not told either.
    changed = await whole.notifications("valuation_label_changed")
    assert [m.split(" (score")[0] for m in changed] == ["Late Fund: on price → overpriced"]
    assert not any("Spike Fund" in m for m in changed)
    [month] = await whole.notifications("plan_month_started")
    assert month.startswith("December 2026 plan is ready")
    assert await whole.notifications("limit_price_reached") == []


async def test_a_handler_that_always_fails_is_retried_dead_lettered_and_reported(
    whole: Whole, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def failing(_self: RaiseNotification, _requests: Any) -> int:
        raise RuntimeError("notifications down (test)")

    monkeypatch.setattr(RaiseNotification, "raise_all", failing)
    whole.provider(NOV_25, {0: [NOV_25]})

    await whole.chain.run_job(WED_EVENING)
    for _ in range(8):  # past every backoff, up to the attempt limit
        whole.chain.clock.advance(timedelta(hours=1))
        await whole.chain.drain()

    state = await whole.state()
    assert [m for k, m, _ in state["notifications"] if k == "event_dead_lettered"]
    assert not [m for k, m, _ in state["notifications"] if k == "valuation_label_changed"]
    assert state["plans"]  # the earlier steps stay committed
    assert any(label[1] == "overpriced" for label in state["labels"])


async def test_every_step_logs_one_metrics_line_under_the_job_correlation_id(
    whole: Whole,
) -> None:
    whole.provider(NOV_25, {0: [NOV_25]})
    whole.close(NOV_25, "51.0000")

    with structlog.testing.capture_logs() as logs:
        await whole.chain.run_job(WED_EVENING)

    lines = [entry for entry in logs if entry["event"] == "chain_step"]
    job = str(whole.chain.received[-1].job_run_id)
    assert {line["correlation_id"] for line in lines} == {job}
    by_step = {
        s: [line for line in lines if line["step"] == s]
        for s in ("valuation", "withdrawal", "notifications")
    }
    [valuation] = by_step["valuation"]
    [withdrawal] = by_step["withdrawal"]
    assert valuation["trading_day"] == "2026-11-25"
    assert valuation["is_latest"] is True
    assert valuation["symbols_recalculated"] >= 3
    assert valuation["symbols_failed"] == 0
    assert valuation["labels_announced"] == 1
    assert valuation["cache_entries_written"] > 0
    assert withdrawal["plans_stored"] == 1
    assert withdrawal["plan_months_announced"] == 1
    assert withdrawal["limit_prices_reached"] == 1
    assert {line["is_latest"] for line in by_step["notifications"]} == {True}
    by_type = {line["event_type"]: line for line in by_step["notifications"]}
    assert by_type["valuation.ValuationLabelChanged"]["trading_day"] == "2026-11-25"
    assert by_type["withdrawal.LimitPriceReached"]["trading_day"] == "2026-11-25"
    assert sorted(line["event_type"] for line in by_step["notifications"]) == [
        "valuation.ValuationLabelChanged",
        "withdrawal.LimitPriceReached",
        "withdrawal.PlanMonthStarted",
    ]
    assert sum(line["notifications_raised"] for line in by_step["notifications"]) == 3
    for line in lines:
        assert isinstance(line["duration_ms"], int)
        for key, value in line.items():
            assert not isinstance(value, float | Decimal), key
            assert not any(
                word in key for word in ("amount", "price_", "quantity", "close", "holding")
            ), key


async def test_the_limit_price_comes_from_real_valuations_and_the_close_from_the_stored_prices(
    daily_chain: DailyChain,
) -> None:
    """Withdrawal's reads are the real valuation API and the stored daily closes; only the
    portfolio is a fake (its holdings need no real transactions here)."""
    whole = await Whole.build(daily_chain, real_reads=True)
    whole.provider(NOV_25, {2: [NOV_25]})  # the held fund jumps: its close tops its high target

    await whole.chain.run_job(WED_EVENING)

    [message] = await whole.notifications("limit_price_reached")
    async with whole.chain.engine.connect() as conn:
        stored_close = (
            await conn.execute(
                text(
                    "SELECT adjusted_close FROM marketdata.price_daily"
                    " WHERE symbol_id = :id AND day = :day"
                ),
                {"id": whole.held.value, "day": NOV_25},
            )
        ).scalar_one()
        [limit] = (
            await conn.execute(
                text(
                    "SELECT DISTINCT s.limit_price FROM withdrawal.plan_sale s"
                    " WHERE s.symbol_id = :id"
                ),
                {"id": whole.held.value},
            )
        ).scalars()
    [valuation] = (
        await whole.chain.app.state.valuation_api.window_valuations(
            [whole.held], SellWindow.months(1)
        )
    ).items.values()
    assert valuation.high_target is not None
    assert limit == valuation.high_target.amount.quantize(Decimal("0.01"), rounding=ROUND_FLOOR)
    assert limit != Decimal("50.00")  # not the fake's target
    assert limit < stored_close
    assert message == (
        f"Held Fund closed at €{stored_close:,.2f}, above this month's limit €{limit:,.2f}."
    )

"""Seam 1 of spec 12 ticket 04: `ValuationsRecalculated` -> daily plan recalculation -> "New plan
month" notification, on the migrated database with the dispatcher drained.

The plan reads a fake portfolio (one held fund) and fake valuations; the daily label recalculation
before it is the subject of ticket 02, so most tests publish `ValuationsRecalculated` directly and
one starts at `DailyPricesUpdated`.
"""

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.notifications.adapters.inbound.events import subscriptions as notifications_subscriptions
from app.notifications.application.commands.raise_notification import RaiseNotification
from app.platform.database import create_session_factory
from app.platform.events.outbox import OutboxEventPublisher
from app.portfolio.application.api import (
    TransactionRecorded,
    TransactionSnapshot,
    TransactionSource,
    TransactionType,
)
from app.ports.events import DomainEvent
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.api import RecalculationSource, ValuationsRecalculated
from app.withdrawal.adapters.inbound.events import subscriptions as withdrawal_subscriptions
from tests.daily_chain.test_label_change_alert import ChainUnderTest
from tests.support.daily_chain import WED, DailyChain, open_daily_chain
from tests.support.n_plus_one import query_budget
from tests.withdrawal.fakes import (
    FakeMarketdata,
    FakePortfolio,
    FakeValuation,
    cash_flow,
    holding,
)
from tests.withdrawal.fakes import valuation as window_valuation

FUND = SymbolId(UUID(int=0x3001))
NOV_26, NOV_27, NOV_30 = date(2026, 11, 26), date(2026, 11, 27), date(2026, 11, 30)
DEC_1, DEC_2, DEC_3 = date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)
KIND = "plan_month_started"


class PlanChain:
    """The daily chain with withdrawal's and notifications' real subscriptions."""

    def __init__(self, chain: DailyChain) -> None:
        self.chain = chain
        self._n = 0
        state = chain.app.state
        state.portfolio_api = FakePortfolio(rows=[holding(FUND, "100", "5000.00")])
        state.valuation_api = FakeValuation(items={FUND: window_valuation(FUND, 40, "50")})
        self.prices = FakeMarketdata()
        marketdata = self.prices
        chain.with_subscriptions(
            [
                *withdrawal_subscriptions(
                    lambda: state.portfolio_api,
                    lambda: state.valuation_api,
                    lambda: marketdata,
                    lambda: state.longevity_cache,
                    state.ids,
                    lambda: None,
                    state.compute,
                ),
                *notifications_subscriptions(chain.marketdata),
            ]
        )

    async def set_target(self, year: int = 2026, target: str = "12000") -> None:
        async with self.chain.engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO withdrawal.withdrawal_year (year, target, dividends_count)"
                    " VALUES (:year, :target, false)"
                ),
                {"year": year, "target": target},
            )

    def recalculated(
        self,
        day: date,
        *,
        is_latest: bool = True,
        source: RecalculationSource = RecalculationSource.DAILY,
        symbols: Sequence[SymbolId] = (FUND,),
    ) -> ValuationsRecalculated:
        self._n += 1
        return ValuationsRecalculated(
            event_id=UUID(int=(14 << 100) | self._n),
            occurred_at=datetime(2026, 11, 25, 20, 0, tzinfo=UTC),
            trading_day=day,
            symbol_ids=[s.value for s in symbols],
            is_latest=is_latest,
            source=source,
            job_run_id=None if source is RecalculationSource.SETTINGS else UUID(int=self._n),
        )

    async def publish(self, *events: DomainEvent) -> None:
        async with self.chain.app.state.session_factory() as session, session.begin():
            await OutboxEventPublisher(session, "valuation").publish_all(events)
        with query_budget():
            await self.chain.drain()

    async def snapshots(self) -> list[tuple[date, str]]:
        async with self.chain.engine.connect() as conn:
            rows = await conn.execute(
                text(
                    "SELECT plan_date, trigger FROM withdrawal.plan_snapshot"
                    " ORDER BY created_at, plan_date"
                )
            )
            return [(r[0], r[1]) for r in rows]

    async def notifications(self) -> list[Any]:
        async with self.chain.engine.connect() as conn:
            rows = await conn.execute(
                text(
                    "SELECT title, message, severity, link_screen, link_id, dedup_key"
                    " FROM notifications.notification WHERE kind = :kind ORDER BY created_at"
                ),
                {"kind": KIND},
            )
            return list(rows)

    async def announced(self) -> list[str]:
        async with self.chain.engine.connect() as conn:
            rows = await conn.execute(
                text("SELECT plan_month FROM withdrawal.plan_month_announcement")
            )
            return [r[0] for r in rows]


@pytest.fixture
async def plan(daily_chain: DailyChain) -> AsyncIterator[PlanChain]:
    yield PlanChain(daily_chain)


async def test_the_first_daily_run_of_a_month_stores_a_plan_and_announces_it_once(
    plan: PlanChain,
) -> None:
    await plan.set_target()

    await plan.publish(plan.recalculated(NOV_26))
    [(title, message, severity, screen, link_id, key)] = await plan.notifications()

    assert await plan.snapshots() == [(NOV_26, "daily")]
    assert (title, severity, screen, link_id, key) == (
        "New plan month",
        "info",
        "withdrawal_plan",
        None,
        "month:2026-11",
    )
    # 12000 over the two months left (Nov, Dec) is 6000; overpriced multiplier 1.5.
    assert message == "November 2026 plan is ready: sell ≈ €9,000.00."

    await plan.publish(plan.recalculated(NOV_27))

    assert len(await plan.notifications()) == 1
    assert await plan.snapshots() == [(NOV_26, "daily")]  # same inputs, same month

    await plan.publish(plan.recalculated(DEC_1))
    [_, (_, december, *_)] = await plan.notifications()

    assert december.startswith("December 2026 plan is ready: sell ≈ €")
    assert [d for d, _ in await plan.snapshots()] == [NOV_26, DEC_1]


async def test_a_scaling_an_earlier_test_left_behind_does_not_reach_the_plan(
    migrated_url: str,
) -> None:
    """Spec 13 decision 8: the withdrawal settings tests leave overpriced = 3 in the one settings
    row, which no truncate clears. When they ran first, November's alert said EUR 12,000.00.
    This test plants the leak itself, so it guards the reset in the daily-chain `_reset`: it fails
    when that UPDATE is removed. The leaker's side (the `engine` teardown in
    tests/withdrawal/conftest.py) is shown by the failing order `uv run pytest -p no:randomly
    tests/withdrawal/test_withdrawal_inputs_api.py tests/daily_chain/test_plan_month_alert.py`,
    which needs both resets removed."""
    earlier_test = create_async_engine(migrated_url)
    async with earlier_test.begin() as conn:
        await conn.execute(text("UPDATE withdrawal.withdrawal_settings SET overpriced = 3"))
    await earlier_test.dispose()

    async with open_daily_chain(migrated_url) as chain:
        plan = PlanChain(chain)
        await plan.set_target()
        await plan.publish(plan.recalculated(NOV_26))
        [(_, message, *_)] = await plan.notifications()

    assert message == "November 2026 plan is ready: sell ≈ €9,000.00."


async def test_an_event_an_earlier_test_left_in_another_modules_outbox_is_not_delivered(
    migrated_url: str,
) -> None:
    """Spec 13 decision 8: the portfolio tests leave their `TransactionRecorded` events in
    `portfolio.outbox`. The chain's drain delivered them, and withdrawal stored an extra
    `(2026-11-25, transactions-changed)` snapshot. This test plants such an event itself, so it
    guards the event-table truncate in the daily-chain `_reset`. Failing order (with that truncate
    narrowed to the chain's own modules and the portfolio fixture's teardown removed):
    `uv run pytest -p no:randomly tests/portfolio/test_edit_delete_api.py
    tests/daily_chain/test_plan_month_alert.py::test_a_redelivery_a_rerun_day_and_a_settings_rerun_add_nothing`."""
    left_behind = TransactionRecorded(
        event_id=UUID(int=0x5001),
        occurred_at=datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
        transaction=TransactionSnapshot(
            transaction_id=UUID(int=0x5002),
            type=TransactionType.BUY,
            symbol_id=FUND.value,
            trade_date=date(2026, 11, 20),
            quantity=Decimal(1),
            price=Decimal(50),
            amount=Decimal(-50),
            fees=Decimal(0),
            source=TransactionSource.MANUAL,
        ),
    )
    earlier_test = create_async_engine(migrated_url)
    async with create_session_factory(earlier_test)() as session, session.begin():
        await OutboxEventPublisher(session, "portfolio").publish(left_behind)
    await earlier_test.dispose()

    async with open_daily_chain(migrated_url) as chain:
        plan = PlanChain(chain)
        await plan.set_target()
        await plan.publish(plan.recalculated(DEC_1))
        snapshots = await plan.snapshots()

    assert snapshots == [(DEC_1, "daily")]


async def test_a_catch_up_plans_each_month_and_announces_the_latest_once(plan: PlanChain) -> None:
    await plan.set_target()

    await plan.publish(
        plan.recalculated(NOV_27, is_latest=False),
        plan.recalculated(NOV_30, is_latest=False, symbols=()),  # no Symbol list needed
        plan.recalculated(DEC_1, is_latest=False, symbols=()),
        plan.recalculated(DEC_2, is_latest=False, symbols=()),
        plan.recalculated(DEC_3),
    )

    assert await plan.snapshots() == [(NOV_30, "daily"), (DEC_3, "daily")]
    [(_, message, *_)] = await plan.notifications()
    assert message.startswith("December 2026 plan is ready: sell ≈ €")
    assert await plan.announced() == ["2026-12"]


async def test_a_redelivery_a_rerun_day_and_a_settings_rerun_add_nothing(plan: PlanChain) -> None:
    await plan.set_target()
    december = plan.recalculated(DEC_1)
    await plan.publish(december)
    async with plan.chain.engine.begin() as conn:  # every delivery runs again
        await conn.execute(
            text("UPDATE valuation.outbox_delivery SET status = 'pending', attempts = 0")
        )
        await conn.execute(
            text("UPDATE withdrawal.outbox_delivery SET status = 'pending', attempts = 0")
        )
    await plan.chain.drain()

    await plan.publish(plan.recalculated(DEC_1))  # the day rerun: a new event ID
    await plan.publish(plan.recalculated(DEC_1, source=RecalculationSource.SETTINGS))

    assert len(await plan.notifications()) == 1
    assert await plan.snapshots() == [(DEC_1, "daily")]


async def test_no_yearly_target_gives_no_plan_and_no_alert_until_one_is_set(
    plan: PlanChain,
) -> None:
    await plan.publish(plan.recalculated(NOV_26))

    assert await plan.snapshots() == []
    assert await plan.notifications() == []

    await plan.set_target()
    await plan.publish(plan.recalculated(NOV_27))

    assert [m.startswith("November 2026") for _, m, *_ in await plan.notifications()] == [True]


async def test_a_month_with_nothing_to_sell_says_so(plan: PlanChain) -> None:
    await plan.set_target(target="0")

    await plan.publish(plan.recalculated(NOV_26))

    [(_, message, *_)] = await plan.notifications()
    assert message == "November 2026 plan is ready: nothing to sell this month."


async def test_a_late_event_of_an_earlier_month_does_not_move_the_plan_backwards(
    plan: PlanChain,
) -> None:
    await plan.set_target()
    await plan.publish(plan.recalculated(DEC_1))

    await plan.publish(plan.recalculated(NOV_30, is_latest=False))

    assert await plan.snapshots() == [(DEC_1, "daily")]


async def test_a_late_event_of_an_earlier_day_in_the_same_month_stores_no_cut_off_plan(
    plan: PlanChain,
) -> None:
    """The plan of DEC_1 would miss the sale of DEC_2, so it must not be stored after DEC_3's."""
    await plan.set_target()
    portfolio = plan.chain.app.state.portfolio_api
    portfolio.flows.append(cash_flow(DEC_2, TransactionType.SELL, "1000", FUND))
    await plan.publish(plan.recalculated(DEC_3))

    await plan.publish(plan.recalculated(DEC_1, is_latest=False))

    assert await plan.snapshots() == [(DEC_3, "daily")]


async def test_a_failure_after_the_plan_committed_keeps_it_and_the_alert_comes_on_retry(
    plan: PlanChain, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plan month is stored and announced in withdrawal's transaction; the notification is
    another module's transaction (ADR 0018). If it fails, the announcement is not lost."""
    await plan.set_target()
    original = RaiseNotification.raise_all
    calls = 0

    async def flaky(self: RaiseNotification, requests: Any) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("notifications down (test)")
        await original(self, requests)

    monkeypatch.setattr(RaiseNotification, "raise_all", flaky)

    await plan.publish(plan.recalculated(DEC_1))

    assert await plan.snapshots() == [(DEC_1, "daily")]
    assert await plan.announced() == ["2026-12"]
    assert await plan.notifications() == []

    retry_at = datetime(2026, 11, 25, 23, 0, tzinfo=UTC)
    async with plan.chain.engine.begin() as conn:
        # Due by the fake clock, not the database's: the dispatcher compares against the Clock.
        await conn.execute(
            text("UPDATE withdrawal.outbox_delivery SET next_attempt_at = :due"),
            {"due": retry_at - timedelta(days=1)},
        )
    plan.chain.clock.advance(retry_at - plan.chain.clock.now())
    await plan.chain.drain()

    assert len(await plan.notifications()) == 1
    assert await plan.snapshots() == [(DEC_1, "daily")]


async def test_a_daily_price_update_leads_to_a_plan_and_one_alert(daily_chain: DailyChain) -> None:
    """From `DailyPricesUpdated`: the real label recalculation, then the plan, then the alert."""
    chain = ChainUnderTest(daily_chain)
    state = daily_chain.app.state
    ids = await chain.symbols(2)
    state.portfolio_api = FakePortfolio(rows=[holding(ids[0], "100", "5000.00")])
    state.valuation_api = FakeValuation(items={ids[0]: window_valuation(ids[0], 40, "50")})
    marketdata = FakeMarketdata()
    daily_chain.with_subscriptions(
        withdrawal_subscriptions(
            lambda: state.portfolio_api,
            lambda: state.valuation_api,
            lambda: marketdata,
            lambda: state.longevity_cache,
            state.ids,
            lambda: None,
            state.compute,
        )
    )
    async with daily_chain.engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO withdrawal.withdrawal_year (year, target, dividends_count)"
                " VALUES (2026, 12000, false)"
            )
        )
    await chain.wednesday()

    # No query budget here: this chain is four dispatcher passes deep, and each pass polls every
    # outbox (the budgets above cover the passes of the plan and notification steps).
    async with state.session_factory() as session, session.begin():
        await OutboxEventPublisher(session, "marketdata").publish_all([chain.event(WED, ids)])
    await daily_chain.drain()

    async with daily_chain.engine.connect() as conn:
        snapshots = (
            await conn.execute(text("SELECT plan_date, trigger FROM withdrawal.plan_snapshot"))
        ).all()
    [(_, message)] = await _plan_month_notifications(daily_chain)
    assert [(d, t) for d, t in snapshots] == [(WED, "daily")]
    assert message == "November 2026 plan is ready: sell ≈ €9,000.00."


async def _plan_month_notifications(chain: DailyChain) -> list[Any]:
    async with chain.engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT title, message FROM notifications.notification WHERE kind = :k"),
            {"k": KIND},
        )
        return [tuple(r) for r in rows]

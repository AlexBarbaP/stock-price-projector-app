"""Seam 1 of spec 12 ticket 05: `ValuationsRecalculated` -> plan -> limit-price check on the
latest day -> "Limit price reached" notification, on the migrated database with the dispatcher
drained. The fake fund's limit price is EUR 50.00 in every month (its fake high target).
"""

import logging
from collections.abc import AsyncIterator
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import text

from app.shared_kernel.date_range import DateRange
from app.valuation.application.api import RecalculationSource
from tests.daily_chain.test_plan_month_alert import (
    DEC_1,
    DEC_2,
    FUND,
    NOV_26,
    NOV_27,
    NOV_30,
    PlanChain,
)
from tests.support.daily_chain import DailyChain
from tests.withdrawal.fakes import holding, symbol
from tests.withdrawal.fakes import valuation as window_valuation

KIND = "limit_price_reached"
OTHER = symbol(0x3002)


@pytest.fixture
async def plan(daily_chain: DailyChain) -> AsyncIterator[PlanChain]:
    async with daily_chain.engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.symbol (id, isin, exchange, ticker, name, currency,"
                " backfill_state) VALUES (:id, 'ZZTEST000004', 'XETR', 'FAKE.DE',"
                " 'Fake World Fund', 'EUR', 'complete')"
            ),
            {"id": FUND.value},
        )
    chain = PlanChain(daily_chain)
    await chain.set_target()
    yield chain


def close(plan: PlanChain, day: date, value: str, symbol_id: Any = FUND) -> None:
    plan.prices.closes.setdefault(symbol_id, {})[day] = Decimal(value)


async def limit_notifications(plan: PlanChain) -> list[Any]:
    async with plan.chain.engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT title, message, severity, link_screen, link_id, dedup_key"
                " FROM notifications.notification WHERE kind = :kind ORDER BY created_at"
            ),
            {"kind": KIND},
        )
        return list(rows)


async def test_a_latest_close_above_the_limit_raises_one_notification_with_close_and_limit(
    plan: PlanChain,
) -> None:
    close(plan, NOV_26, "51.2500")

    await plan.publish(plan.recalculated(NOV_26))

    assert await limit_notifications(plan) == [
        (
            "Limit price reached",
            "Fake World Fund closed at €51.25, above this month's limit €50.00.",
            "info",
            "withdrawal_plan",
            None,
            f"limit:{FUND.value}:2026-11",
        )
    ]


async def test_a_close_equal_to_the_limit_counts_and_one_below_does_not(plan: PlanChain) -> None:
    close(plan, NOV_26, "49.9999")
    await plan.publish(plan.recalculated(NOV_26))
    assert await limit_notifications(plan) == []

    close(plan, NOV_27, "50.0000")
    await plan.publish(plan.recalculated(NOV_27))
    assert len(await limit_notifications(plan)) == 1


async def test_two_symbols_are_checked_with_one_close_read(plan: PlanChain) -> None:
    state = plan.chain.app.state
    state.portfolio_api.rows = [holding(FUND, "100", "5000.00"), holding(OTHER, "100", "5000.00")]
    state.valuation_api.items[OTHER] = window_valuation(OTHER, 40, "50")
    close(plan, NOV_26, "55.0000")
    close(plan, NOV_26, "56.0000", OTHER)

    await plan.publish(plan.recalculated(NOV_26, symbols=(FUND, OTHER)))

    assert len(await limit_notifications(plan)) == 2
    day_reads = [
        ids for ids, period in plan.prices.batch_calls if period == DateRange(NOV_26, NOV_26)
    ]
    assert [set(ids) for ids in day_reads] == [{FUND, OTHER}]  # one read for both Symbols


async def test_a_symbol_not_suggested_this_month_raises_nothing(plan: PlanChain) -> None:
    close(plan, NOV_26, "40.0000")
    close(plan, NOV_26, "900.0000", OTHER)  # not held, so not suggested

    await plan.publish(plan.recalculated(NOV_26, symbols=(FUND, OTHER)))

    assert await limit_notifications(plan) == []


async def test_a_month_with_nothing_to_sell_raises_nothing(plan: PlanChain) -> None:
    async with plan.chain.engine.begin() as conn:
        await conn.execute(text("UPDATE withdrawal.withdrawal_year SET target = 0"))
    close(plan, NOV_26, "60.0000")

    await plan.publish(plan.recalculated(NOV_26))

    assert await limit_notifications(plan) == []


async def test_the_next_day_above_adds_none_and_the_next_plan_month_adds_one(
    plan: PlanChain,
) -> None:
    for day in (NOV_26, NOV_27, NOV_30, DEC_1, DEC_2):
        close(plan, day, "55.0000")

    await plan.publish(plan.recalculated(NOV_26))
    await plan.publish(plan.recalculated(NOV_27))
    await plan.publish(plan.recalculated(NOV_30))
    assert [k for *_, k in await limit_notifications(plan)] == [f"limit:{FUND.value}:2026-11"]

    await plan.publish(plan.recalculated(DEC_1))
    await plan.publish(plan.recalculated(DEC_2))
    keys = [k for *_, k in await limit_notifications(plan)]
    assert keys == [f"limit:{FUND.value}:2026-11", f"limit:{FUND.value}:2026-12"]


async def test_a_catch_up_checks_the_latest_day_only(plan: PlanChain) -> None:
    close(plan, NOV_26, "60.0000")  # an earlier day above the limit
    close(plan, NOV_27, "45.0000")  # the latest day below it

    await plan.publish(
        plan.recalculated(NOV_26, is_latest=False, symbols=()),
        plan.recalculated(NOV_27),
    )

    assert await limit_notifications(plan) == []


async def test_a_catch_up_raises_for_the_latest_day_when_it_is_above(plan: PlanChain) -> None:
    close(plan, NOV_26, "40.0000")
    close(plan, NOV_27, "60.0000")

    await plan.publish(
        plan.recalculated(NOV_26, is_latest=False, symbols=()),
        plan.recalculated(NOV_27),
    )

    [(_, message, *_)] = await limit_notifications(plan)
    assert message == "Fake World Fund closed at €60.00, above this month's limit €50.00."


async def test_a_redelivery_a_rerun_day_and_a_settings_rerun_raise_one_notification(
    plan: PlanChain,
) -> None:
    close(plan, NOV_26, "51.0000")
    await plan.publish(plan.recalculated(NOV_26))
    async with plan.chain.engine.begin() as conn:  # every delivery runs again
        await conn.execute(
            text("UPDATE valuation.outbox_delivery SET status = 'pending', attempts = 0")
        )
        await conn.execute(
            text("UPDATE withdrawal.outbox_delivery SET status = 'pending', attempts = 0")
        )
    await plan.chain.drain()

    await plan.publish(plan.recalculated(NOV_26))  # the day rerun: a new event ID
    await plan.publish(plan.recalculated(NOV_26, source=RecalculationSource.SETTINGS))

    assert len(await limit_notifications(plan)) == 1


async def test_a_latest_day_without_a_close_raises_nothing(plan: PlanChain) -> None:
    await plan.publish(plan.recalculated(NOV_26))

    assert await limit_notifications(plan) == []


async def test_no_price_appears_in_a_log_line(
    plan: PlanChain, caplog: pytest.LogCaptureFixture
) -> None:
    close(plan, NOV_26, "51.2500")
    caplog.set_level(logging.DEBUG)

    await plan.publish(plan.recalculated(NOV_26))

    assert len(await limit_notifications(plan)) == 1
    assert "51.25" not in caplog.text
    assert "50.00" not in caplog.text

"""Stale plan prices (spec 14 ticket 07): a Plan prices as of is stale once it falls before the
last Trading day before today (Amsterdam dates)."""

from datetime import date

import pytest

from app.withdrawal.domain.plan_snapshot import prices_stale


@pytest.mark.parametrize(
    ("prices_day", "today", "stale"),
    [
        (date(2026, 11, 20), date(2026, 11, 23), False),  # Friday's prices on Monday
        (date(2026, 11, 19), date(2026, 11, 23), True),  # Thursday's on Monday: Friday missing
        (date(2026, 11, 23), date(2026, 11, 24), False),  # Monday's on Tuesday
        (date(2026, 11, 22), date(2026, 11, 24), True),  # Sunday's on Tuesday: Monday missing
        (date(2026, 11, 20), date(2026, 11, 22), False),  # Friday's on Sunday
        (date(2026, 11, 24), date(2026, 11, 24), False),  # today's
    ],
)
def test_prices_are_stale_once_a_trading_day_is_missed(
    prices_day: date, today: date, stale: bool
) -> None:
    assert prices_stale(prices_day, today) is stale

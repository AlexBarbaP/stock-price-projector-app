"""Seam 2 of spec 12 ticket 04: when a Plan month counts as new (hand-worked cases)."""

import pytest

from app.withdrawal.domain.plan_month_announcement import is_new_plan_month


@pytest.mark.parametrize(
    ("announced", "plan_month", "expected"),
    [
        ("2026-11", "2026-11", False),  # the same month: announced already
        ("2026-11", "2026-12", True),  # the next month
        ("2026-09", "2026-12", True),  # a gap of several months: one new month
        ("2026-12", "2027-01", True),  # December to January
        (None, "2026-11", True),  # nothing announced yet
        ("2026-12", "2026-11", False),  # never backwards
    ],
)
def test_a_plan_month_is_new_when_later_than_the_announced_one(
    announced: str | None, plan_month: str, expected: bool
) -> None:
    assert is_new_plan_month(announced, plan_month) is expected

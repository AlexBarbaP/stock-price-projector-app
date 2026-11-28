"""Plan-month notifications name the month in English whatever the process locale."""

import calendar
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.notifications.adapters.inbound.events import plan_month_started_request
from app.withdrawal.application.api import PlanMonthStarted

ENGLISH = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def _event(plan_month: str) -> PlanMonthStarted:
    return PlanMonthStarted(
        event_id=UUID(int=1),
        occurred_at=datetime(2026, 12, 1, tzinfo=UTC),
        plan_month=plan_month,
        snapshot_id=UUID(int=2),
        month_amount=Decimal("100"),
    )


@pytest.mark.parametrize("number", range(1, 13))
def test_the_month_name_is_english_when_the_locale_names_months_otherwise(
    monkeypatch: pytest.MonkeyPatch, number: int
):
    # What `calendar.month_name` returns under a non-English locale.
    monkeypatch.setattr(calendar, "month_name", [""] + [f"maand{n}" for n in range(1, 13)])
    message = plan_month_started_request(_event(f"2026-{number:02d}")).message
    assert message.startswith(f"{ENGLISH[number - 1]} 2026 plan is ready")

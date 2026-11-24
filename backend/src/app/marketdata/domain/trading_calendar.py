"""TradingCalendar: which days the daily job owes an update for (pure, stdlib only).

A trading day is any weekday in Europe/Amsterdam. Public holidays are not modelled: a weekday
with no bar from the provider is skipped by the use case.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

AMSTERDAM = ZoneInfo("Europe/Amsterdam")
_SATURDAY = 5


def _is_weekday(day: date) -> bool:
    return day.weekday() < _SATURDAY


class TradingCalendar:
    def latest_due_day(self, now: datetime, job_time: time) -> date:
        """The newest weekday whose job time has passed at `now`."""
        local = now.astimezone(AMSTERDAM)
        day = (
            local.date()
            if local.time().replace(tzinfo=None) >= job_time
            else (local.date() - timedelta(days=1))
        )
        while not _is_weekday(day):
            day -= timedelta(days=1)
        return day

    def due_trading_days(self, now: datetime, job_time: time, after: date | None) -> list[date]:
        """Weekdays after `after` up to the latest due day, oldest first.

        With no earlier success (`after` is None) only the latest due day is owed.
        """
        latest = self.latest_due_day(now, job_time)
        if after is None:
            return [latest]
        days: list[date] = []
        day = after + timedelta(days=1)
        while day <= latest:
            if _is_weekday(day):
                days.append(day)
            day += timedelta(days=1)
        return days

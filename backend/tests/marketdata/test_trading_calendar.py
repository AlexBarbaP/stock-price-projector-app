"""TradingCalendar: weekdays in Europe/Amsterdam, due once the job time has passed."""

from datetime import UTC, date, datetime, time

from app.marketdata.domain.trading_calendar import TradingCalendar

JOB_TIME = time(18, 30)
CALENDAR = TradingCalendar()


def _utc(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


def test_a_monday_morning_start_after_a_friday_miss_returns_friday_only():
    # Monday 2026-11-23 08:00 Amsterdam (UTC+1) = 07:00 UTC; last success Thursday.
    due = CALENDAR.due_trading_days(_utc(2026, 11, 23, 7), JOB_TIME, after=date(2026, 11, 19))

    assert due == [date(2026, 11, 20)]


def test_before_the_job_time_today_is_not_due():
    # Tuesday 17:00 Amsterdam: today's 18:30 has not passed, Monday is the latest due day.
    due = CALENDAR.due_trading_days(_utc(2026, 11, 24, 16), JOB_TIME, after=date(2026, 11, 20))

    assert due == [date(2026, 11, 23)]


def test_after_the_job_time_today_is_due():
    due = CALENDAR.due_trading_days(_utc(2026, 11, 24, 17, 30), JOB_TIME, after=date(2026, 11, 23))

    assert due == [date(2026, 11, 24)]


def test_a_week_of_absence_returns_five_weekdays_oldest_first():
    due = CALENDAR.due_trading_days(_utc(2026, 11, 27, 20), JOB_TIME, after=date(2026, 11, 20))

    assert due == [date(2026, 11, d) for d in (23, 24, 25, 26, 27)]


def test_weekends_are_never_due():
    due = CALENDAR.due_trading_days(_utc(2026, 11, 22, 12), JOB_TIME, after=date(2026, 11, 20))

    assert due == []


def test_the_local_date_decides_not_the_utc_date():
    # 2026-07-14 23:00 UTC is 01:00 on the 15th in Amsterdam (UTC+2): the 14th is the latest due.
    due = CALENDAR.due_trading_days(_utc(2026, 7, 14, 23), JOB_TIME, after=date(2026, 7, 13))

    assert due == [date(2026, 7, 14)]


def test_with_no_earlier_success_only_the_latest_due_day_is_returned():
    due = CALENDAR.due_trading_days(_utc(2026, 11, 24, 20), JOB_TIME, after=None)

    assert due == [date(2026, 11, 24)]


def test_a_success_in_the_future_leaves_nothing_due():
    due = CALENDAR.due_trading_days(_utc(2026, 11, 24, 20), JOB_TIME, after=date(2026, 11, 24))

    assert due == []

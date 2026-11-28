"""The notifications chain step claims `is_latest` and a correlation ID only for events of a daily
run; a pass that mixes a daily run's events with a settings rerun's still logs the run."""

from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import structlog.testing

from app.notifications.adapters.inbound.events import _step  # pyright: ignore[reportPrivateUsage]
from app.valuation.application.api import ValuationLabel, ValuationLabelChanged

AT = datetime(2026, 11, 25, 20, 0, tzinfo=UTC)
RUN = UUID(int=7)


def _event(n: int, job_run_id: UUID | None) -> ValuationLabelChanged:
    return ValuationLabelChanged(
        event_id=UUID(int=n),
        occurred_at=AT,
        symbol_id=UUID(int=100 + n),
        old_label=ValuationLabel.ON_PRICE,
        new_label=ValuationLabel.OVERPRICED,
        score=12,
        last_price_date=date(2026, 11, 25),
        job_run_id=job_run_id,
    )


def _line(*events: ValuationLabelChanged) -> Mapping[str, Any]:
    with structlog.testing.capture_logs() as logs, _step(events):
        pass
    [line] = [x for x in logs if x["event"] == "chain_step"]
    return line


def test_a_settings_rerun_claims_neither_a_latest_day_nor_a_run() -> None:
    line = _line(_event(1, None))

    assert line["is_latest"] is None
    assert line["correlation_id"] is None


def test_a_pass_with_a_daily_run_event_before_a_settings_event_still_logs_the_run() -> None:
    line = _line(_event(1, RUN), _event(2, None))

    assert line["is_latest"] is True
    assert line["correlation_id"] == str(RUN)


def test_a_pass_with_a_settings_event_before_a_daily_run_event_logs_the_run() -> None:
    line = _line(_event(1, None), _event(2, RUN))

    assert line["is_latest"] is True
    assert line["correlation_id"] == str(RUN)

"""Market data settings: the minimum quote refresh interval and the daily job time (owner's)."""

from dataclasses import dataclass
from datetime import time

from app.shared_kernel.errors import InvalidValueError

MIN_INTERVAL_MINUTES = 1
MAX_INTERVAL_MINUTES = 1440


@dataclass(frozen=True, slots=True)
class MarketDataSettings:
    min_quote_interval_minutes: int
    job_time: time
    """Local time in Europe/Amsterdam, whole minutes, no time zone attached."""

    def __post_init__(self) -> None:
        if not MIN_INTERVAL_MINUTES <= self.min_quote_interval_minutes <= MAX_INTERVAL_MINUTES:
            raise InvalidValueError(
                f"The refresh interval must be {MIN_INTERVAL_MINUTES} to "
                f"{MAX_INTERVAL_MINUTES} minutes."
            )
        if self.job_time.tzinfo is not None or self.job_time.second or self.job_time.microsecond:
            raise InvalidValueError("The job time must be a time of day in whole minutes.")


DEFAULT_SETTINGS = MarketDataSettings(min_quote_interval_minutes=15, job_time=time(18, 30))

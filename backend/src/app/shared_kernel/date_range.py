"""DateRange: inclusive calendar-date interval with start <= end."""

from dataclasses import dataclass
from datetime import date, datetime

from app.shared_kernel.errors import InvalidValueError


@dataclass(frozen=True, slots=True)
class DateRange:
    start: date
    end: date

    def __post_init__(self) -> None:
        for d in (self.start, self.end):
            # Runtime guard for callers that bypass the type hints.
            if not isinstance(d, date) or isinstance(d, datetime):  # pyright: ignore[reportUnnecessaryIsInstance]
                raise InvalidValueError("DateRange bounds must be dates")
        if self.start > self.end:
            raise InvalidValueError(f"start {self.start} is after end {self.end}")

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

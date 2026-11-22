"""ISIN (ISO 6166): 2-letter country, 9 alphanumerics, Luhn check digit."""

import re
from dataclasses import dataclass

from app.shared_kernel.errors import InvalidValueError

_SHAPE = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")


def _check_digit_valid(isin: str) -> bool:
    # Letters expand to two digits (A=10 .. Z=35); Luhn over the whole string.
    digits = "".join(str(int(c, 36)) for c in isin)
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


@dataclass(frozen=True, slots=True)
class ISIN:
    value: str

    def __post_init__(self) -> None:
        # Runtime guard for callers that bypass the type hints.
        if not isinstance(self.value, str) or not _SHAPE.fullmatch(self.value):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise InvalidValueError(f"malformed ISIN: {self.value!r}")
        if not _check_digit_valid(self.value):
            raise InvalidValueError(f"ISIN check digit mismatch: {self.value!r}")

    @property
    def country(self) -> str:
        return self.value[:2]

    def __str__(self) -> str:
        return self.value

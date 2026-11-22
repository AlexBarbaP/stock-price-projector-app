"""SymbolId: opaque identifier of one exchange listing (a Symbol in the glossary)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.shared_kernel.errors import InvalidValueError


@dataclass(frozen=True, slots=True)
class SymbolId:
    value: UUID

    def __post_init__(self) -> None:
        # Runtime guard for callers that bypass the type hints.
        if not isinstance(self.value, UUID):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise InvalidValueError("SymbolId wraps a UUID")

    @classmethod
    def parse(cls, text: str) -> SymbolId:
        try:
            return cls(UUID(text))
        except ValueError, AttributeError, TypeError:
            raise InvalidValueError(f"not a valid SymbolId: {text!r}") from None

    def __str__(self) -> str:
        return str(self.value)

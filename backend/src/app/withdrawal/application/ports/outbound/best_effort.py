"""Outbound port: a scope whose failure leaves the caller's transaction usable."""

from contextlib import AbstractAsyncContextManager
from typing import Protocol


class BestEffortScope(Protocol):
    def scope(self) -> AbstractAsyncContextManager[None]:
        """Work inside it that raises is undone alone: what the caller wrote before stays."""
        ...

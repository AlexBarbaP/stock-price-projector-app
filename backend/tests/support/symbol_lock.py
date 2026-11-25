"""Fake `SymbolLock` for use-case tests that run in one transaction."""

from collections.abc import Sequence

from app.shared_kernel.symbol_id import SymbolId


class NoSymbolLock:
    def __init__(self) -> None:
        self.acquired: list[SymbolId] = []

    async def acquire(self, symbol_id: SymbolId) -> None:
        self.acquired.append(symbol_id)

    async def acquire_all(self, symbol_ids: Sequence[SymbolId]) -> None:
        self.acquired.extend(sorted(dict.fromkeys(symbol_ids), key=lambda s: s.value))

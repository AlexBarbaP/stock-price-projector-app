"""Fake `SymbolLock` for use-case tests that run in one transaction."""

from app.shared_kernel.symbol_id import SymbolId


class NoSymbolLock:
    def __init__(self) -> None:
        self.acquired: list[SymbolId] = []

    async def acquire(self, symbol_id: SymbolId) -> None:
        self.acquired.append(symbol_id)

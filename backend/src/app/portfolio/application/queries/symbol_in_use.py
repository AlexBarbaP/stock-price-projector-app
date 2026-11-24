"""Query: is a Symbol referenced by any Transaction."""

from app.portfolio.application.ports.outbound.symbol_references import SymbolReferences
from app.shared_kernel.symbol_id import SymbolId


class SymbolInUse:
    def __init__(self, references: SymbolReferences) -> None:
        self._references = references

    async def __call__(self, symbol_id: SymbolId) -> bool:
        return await self._references.any_for(symbol_id)

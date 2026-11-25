"""Symbol lock port: serialises commands that must not interleave for one Symbol.

Adapter: `app.platform.symbol_lock`.
"""

from collections.abc import Sequence
from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


class SymbolLock(Protocol):
    async def acquire(self, symbol_id: SymbolId) -> None:
        """Take the lock on the Symbol for the rest of the current transaction; waits while
        another transaction holds it. It is released by commit or rollback, never explicitly."""
        ...

    async def acquire_all(self, symbol_ids: Sequence[SymbolId]) -> None:
        """Take the locks on several Symbols at once, in one fixed order (so two callers never
        wait on each other crosswise); same lifetime as `acquire`."""
        ...

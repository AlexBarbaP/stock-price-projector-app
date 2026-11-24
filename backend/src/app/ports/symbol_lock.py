"""Symbol lock port: serialises commands that must not interleave for one Symbol.

Adapter: `app.platform.symbol_lock`.
"""

from typing import Protocol

from app.shared_kernel.symbol_id import SymbolId


class SymbolLock(Protocol):
    async def acquire(self, symbol_id: SymbolId) -> None:
        """Take the lock on the Symbol for the rest of the current transaction; waits while
        another transaction holds it. It is released by commit or rollback, never explicitly."""
        ...

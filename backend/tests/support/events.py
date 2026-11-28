"""Test support: empty every module's event tables, so no test hands its events to the next.

A test that records a transaction, a sale or a price leaves rows in its module's `outbox` (and,
once drained, in `outbox_delivery` and the subscribers' `inbox`). A later test that drains the
dispatcher (the daily chain) then delivers those stale events: the plan-month alert stored an
extra `transactions-changed` snapshot after the portfolio tests. The tables are read from the
catalog, so a new module's tables are covered without editing a list.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

_EVENT_TABLES = text(
    "SELECT format('%I.%I', schemaname, tablename) FROM pg_tables"
    " WHERE tablename IN ('outbox', 'outbox_delivery', 'inbox') ORDER BY 1"
)


async def truncate_event_tables(conn: AsyncConnection) -> None:
    """TRUNCATE every `outbox`, `outbox_delivery` and `inbox`, in every schema, in `conn`."""
    names = list((await conn.execute(_EVENT_TABLES)).scalars())
    if names:
        await conn.execute(text("TRUNCATE " + ", ".join(names) + " CASCADE"))


async def clear_event_tables(engine: AsyncEngine) -> None:
    """`truncate_event_tables` in a transaction of its own (a fixture's teardown)."""
    async with engine.begin() as conn:
        await truncate_event_tables(conn)

"""Event subscriptions of the marketdata module, collected by `app.platform.app_factory`.

Handlers run in the dispatcher's transaction and never commit or roll back the `HandlerContext`
session. Queueing a job is not part of that transaction: if the transaction rolls back and the
event is delivered again, the second backfill of the Symbol skips or re-runs harmlessly.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from app.marketdata.application.api import SymbolAdded
from app.ports.events import HandlerContext, Subscription, subscribe


def subscriptions(queue_backfill: Callable[[UUID], None]) -> list[Subscription[Any]]:
    async def on_symbol_added(event: SymbolAdded, ctx: HandlerContext) -> None:
        queue_backfill(event.symbol_id)

    return [
        subscribe(SymbolAdded, "marketdata.backfill_on_symbol_added", "marketdata", on_symbol_added)
    ]

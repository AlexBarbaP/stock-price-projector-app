"""Event subscriptions of the taxation module, collected by `app.platform.app_factory`.

Handlers run in the dispatcher's transaction on the `taxation` schema and never commit or roll
back the `HandlerContext` session. All four opt in to catch-up (task 07-06): the projection is
safe in any delivery order (ADR 0039), so it is completed with any Portfolio event it missed.
Payloads carry quantities and are never logged.
"""

from collections.abc import Sequence
from typing import Any

from app.portfolio.application.api import (
    TransactionDeleted,
    TransactionEdited,
    TransactionRecorded,
    TransactionsImported,
)
from app.ports.events import HandlerContext, Subscription, subscribe, subscribe_many
from app.taxation.adapters.outbound.holding_movements import SqlHoldingMovementRepository
from app.taxation.application.commands.project_holdings import ProjectHoldings


def _project(ctx: HandlerContext) -> ProjectHoldings:
    return ProjectHoldings(SqlHoldingMovementRepository(ctx.session))


async def _on_recorded(event: TransactionRecorded, ctx: HandlerContext) -> None:
    await _project(ctx).on_recorded(event)


async def _on_edited(event: TransactionEdited, ctx: HandlerContext) -> None:
    await _project(ctx).on_edited(event)


async def _on_deleted(event: TransactionDeleted, ctx: HandlerContext) -> None:
    await _project(ctx).on_deleted(event)


async def _on_imported(events: Sequence[TransactionsImported], ctx: HandlerContext) -> None:
    await _project(ctx).on_imported(events)


def subscriptions() -> list[Subscription[Any]]:
    return [
        subscribe(
            TransactionRecorded,
            "taxation.project_on_transaction_recorded",
            "taxation",
            _on_recorded,
            catch_up=True,
        ),
        subscribe(
            TransactionEdited,
            "taxation.project_on_transaction_edited",
            "taxation",
            _on_edited,
            catch_up=True,
        ),
        subscribe(
            TransactionDeleted,
            "taxation.project_on_transaction_deleted",
            "taxation",
            _on_deleted,
            catch_up=True,
        ),
        subscribe_many(
            TransactionsImported,
            "taxation.project_on_transactions_imported",
            "taxation",
            _on_imported,
            catch_up=True,
        ),
    ]

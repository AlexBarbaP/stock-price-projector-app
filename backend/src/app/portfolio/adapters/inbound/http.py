"""HTTP adapter of the portfolio module: record a Transaction by hand."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.platform.database import DbSession
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, CursorPage
from app.platform.problems import (
    ProblemDetails,
    ProblemError,
    ValidationProblem,
    validation_problem,
)
from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.portfolio.adapters.outbound.symbol_catalog import MarketdataSymbolCatalog
from app.portfolio.adapters.outbound.transactions import SqlTransactionReadModel
from app.portfolio.application.commands.delete_transaction import DeleteTransaction
from app.portfolio.application.commands.edit_transaction import (
    EditTransaction,
    EditTransactionCommand,
)
from app.portfolio.application.commands.preview_transaction import PreviewTransaction
from app.portfolio.application.commands.record_transaction import (
    RecordTransaction,
    RecordTransactionCommand,
)
from app.portfolio.application.errors import (
    ConcurrentChangeError,
    InvalidCursorError,
    SymbolNotTrackedError,
)
from app.portfolio.application.queries.list_transactions import ListTransactions
from app.portfolio.application.queries.views import TransactionFilters, TransactionRow
from app.portfolio.domain.errors import (
    InvalidTransactionError,
    NegativeHoldingError,
    UnknownTransactionError,
)
from app.portfolio.domain.transaction import Transaction, TransactionSource, TransactionType
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.rounding import round_quantity
from app.shared_kernel.symbol_id import SymbolId

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/transactions", tags=["transactions"])

# Twelve digits keep quantity x price inside the NUMERIC columns.
_Quantity = Annotated[Decimal, Field(gt=0, max_digits=12)]
_Price = Annotated[Decimal, Field(gt=0, max_digits=12)]
_Fees = Annotated[Decimal, Field(ge=0, max_digits=12)]
_Amount = Annotated[Decimal, Field(gt=0, max_digits=12)]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trade_date: date
    currency: Literal["EUR"] = "EUR"
    """Every amount is EUR; anything else is refused."""


class _TradeBody(_Body):
    symbol_id: UUID
    quantity: _Quantity
    price: _Price
    """Per share, euro."""
    fees: _Fees = Decimal(0)


class BuyRequest(_TradeBody):
    type: Literal["buy"]


class SellRequest(_TradeBody):
    type: Literal["sell"]


class DividendRequest(_Body):
    type: Literal["dividend"]
    symbol_id: UUID
    amount: _Amount


class FeeRequest(_Body):
    type: Literal["fee"]
    symbol_id: UUID | None = None
    """Optional: a fee without a Symbol goes to the account ledger."""
    amount: _Amount


TransactionRequest = Annotated[
    BuyRequest | SellRequest | DividendRequest | FeeRequest, Field(discriminator="type")
]


class TransactionResponse(BaseModel):
    """The stored Transaction: money to the cent, prices 4 dp, quantities 6 dp."""

    id: UUID
    type: TransactionType
    trade_date: date
    symbol_id: UUID | None
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal
    fees: Decimal
    source: TransactionSource
    external_reference: str | None

    @classmethod
    def of(cls, tx: Transaction) -> TransactionResponse:
        return cls(
            id=tx.transaction_id,
            type=tx.type,
            trade_date=tx.trade_date,
            symbol_id=None if tx.symbol_id is None else tx.symbol_id.value,
            quantity=tx.quantity,
            price=None if tx.price is None else tx.price.amount,
            amount=tx.amount.amount,
            fees=tx.fees.amount,
            source=tx.source,
            external_reference=tx.external_reference,
        )


class NegativeHoldingProblem(ProblemDetails):
    """A sell or edit that would take a Symbol's shares below zero on `trade_date`."""

    held: str
    requested: str
    trade_date: str


def _invalid_value_problem(e: Exception) -> ProblemError:
    """A domain refusal as a `ValidationProblem` the form can attach to a field."""
    field = e.field if isinstance(e, InvalidTransactionError) else None
    return validation_problem(field, str(e), "invalid_transaction")


def _command(
    body: BuyRequest | SellRequest | DividendRequest | FeeRequest,
) -> RecordTransactionCommand:
    match body:
        case BuyRequest() | SellRequest():
            return RecordTransactionCommand(
                type=TransactionType(body.type),
                trade_date=body.trade_date,
                symbol_id=SymbolId(body.symbol_id),
                quantity=body.quantity,
                price=body.price,
                fees=body.fees,
            )
        case DividendRequest():
            return RecordTransactionCommand(
                type=TransactionType.DIVIDEND,
                trade_date=body.trade_date,
                symbol_id=SymbolId(body.symbol_id),
                amount=body.amount,
            )
        case FeeRequest():
            return RecordTransactionCommand(
                type=TransactionType.FEE,
                trade_date=body.trade_date,
                symbol_id=None if body.symbol_id is None else SymbolId(body.symbol_id),
                amount=body.amount,
            )


def _record(request: Request, session: DbSession) -> RecordTransaction:
    return RecordTransaction(
        SqlLedgerRepository(session),
        MarketdataSymbolCatalog(request.app.state.marketdata_api),
        OutboxEventPublisher(session, "portfolio", request.app.state.dispatcher.wake),
        request.app.state.clock,
        request.app.state.ids,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"model": ProblemDetails, "description": "Another change to the ledger won the race"},
        422: {
            "model": NegativeHoldingProblem | ValidationProblem,
            "description": "Invalid transaction, untracked Symbol or a negative holding",
        },
    },
)
async def record_transaction(
    body: TransactionRequest, command: Annotated[RecordTransaction, Depends(_record)]
) -> TransactionResponse:
    """Record a buy, sell, dividend or fee by hand (source `manual`)."""
    try:
        tx = await command(_command(body))
    except SymbolNotTrackedError as e:
        raise validation_problem(
            "symbol_id", "This Symbol is not tracked.", "symbol_not_tracked"
        ) from e
    except NegativeHoldingError as e:
        raise ProblemError(
            422,
            str(e),
            type="negative-holding",
            held=str(round_quantity(e.held)),
            requested=str(round_quantity(e.requested)),
            trade_date=e.trade_date.isoformat(),
        ) from e
    except InvalidValueError as e:
        raise _invalid_value_problem(e) from e
    except ConcurrentChangeError as e:
        raise ProblemError(409, "The ledger changed meanwhile; try again.") from e
    return TransactionResponse.of(tx)


# --- POST /transactions/preview (ticket 10) ------------------------------------------------


class TransactionPreview(BaseModel):
    """What the server would store for these values."""

    amount: Decimal
    """Quantity x price rounded half-even to the cent for a buy or sell, else the amount."""


def _preview(request: Request, session: DbSession) -> PreviewTransaction:
    return PreviewTransaction(
        SqlLedgerRepository(session),
        MarketdataSymbolCatalog(request.app.state.marketdata_api),
        request.app.state.ids,
    )


@router.post(
    "/preview",
    responses={
        404: {"model": ProblemDetails, "description": "No Transaction to replace"},
        422: {
            "model": NegativeHoldingProblem | ValidationProblem,
            "description": "Invalid transaction, untracked Symbol or a negative holding",
        },
    },
)
async def preview_transaction(
    body: TransactionRequest,
    command: Annotated[PreviewTransaction, Depends(_preview)],
    transaction_id: UUID | None = None,
) -> TransactionPreview:
    """Validate like record and answer the amount that would be stored; writes nothing.
    `transaction_id` previews an edit of that Transaction instead of a new one."""
    try:
        tx = await command(_command(body), transaction_id)
    except SymbolNotTrackedError as e:
        raise validation_problem(
            "symbol_id", "This Symbol is not tracked.", "symbol_not_tracked"
        ) from e
    except (UnknownTransactionError, NegativeHoldingError, InvalidValueError) as e:
        raise _ledger_problem(e) from e
    return TransactionPreview(amount=tx.amount.amount)


# --- GET /transactions (ticket 04) ---------------------------------------------------------


class TransactionListItem(BaseModel):
    """A row of the list: the stored values plus the Symbol's name and ticker."""

    id: UUID
    type: TransactionType
    trade_date: date
    symbol_id: UUID | None
    symbol_name: str | None
    ticker: str | None
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal
    fees: Decimal
    source: TransactionSource
    external_reference: str | None

    @classmethod
    def of(cls, row: TransactionRow) -> TransactionListItem:
        return cls(**asdict(row))


def _list(request: Request, session: DbSession) -> ListTransactions:
    return ListTransactions(
        SqlTransactionReadModel(session),
        MarketdataSymbolCatalog(request.app.state.marketdata_api),
    )


@router.get(
    "",
    responses={422: {"model": ValidationProblem, "description": "Invalid filter, cursor or limit"}},
)
async def list_transactions(
    query: Annotated[ListTransactions, Depends(_list)],
    symbol: UUID | None = None,
    type: TransactionType | None = None,
    source: TransactionSource | None = None,
    from_date: Annotated[date | None, Query(alias="from")] = None,
    to_date: Annotated[date | None, Query(alias="to")] = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> CursorPage[TransactionListItem]:
    """Transactions newest first (trade date, then ID); `from` and `to` are inclusive."""
    filters = TransactionFilters(
        symbol_id=None if symbol is None else SymbolId(symbol),
        type=type,
        source=source,
        from_date=from_date,
        to_date=to_date,
    )
    try:
        page = await query(filters, cursor=cursor, limit=limit)
    except InvalidCursorError as e:
        raise ProblemError(
            422,
            "Request validation failed.",
            errors=[{"loc": ["query", "cursor"], "msg": "Invalid cursor.", "type": "cursor"}],
        ) from e
    return CursorPage[TransactionListItem](
        items=[TransactionListItem.of(r) for r in page.items], next_cursor=page.next_cursor
    )


# --- Edit and delete (spec 04 ticket 03) ---------------------------------------------------


def _edit(request: Request, session: DbSession) -> EditTransaction:
    return EditTransaction(
        SqlLedgerRepository(session),
        OutboxEventPublisher(session, "portfolio", request.app.state.dispatcher.wake),
        request.app.state.clock,
        request.app.state.ids,
    )


def _delete(request: Request, session: DbSession) -> DeleteTransaction:
    return DeleteTransaction(
        SqlLedgerRepository(session),
        OutboxEventPublisher(session, "portfolio", request.app.state.dispatcher.wake),
        request.app.state.clock,
        request.app.state.ids,
    )


def _ledger_problem(e: Exception) -> ProblemError:
    """Problem for what a refused edit or delete can raise (the use case saved nothing)."""
    if isinstance(e, UnknownTransactionError):
        return ProblemError(404, "No such transaction.")
    if isinstance(e, NegativeHoldingError):
        return ProblemError(
            422,
            str(e),
            type="negative-holding",
            held=str(round_quantity(e.held)),
            requested=str(round_quantity(e.requested)),
            trade_date=e.trade_date.isoformat(),
        )
    if isinstance(e, ConcurrentChangeError):
        return ProblemError(409, "The ledger changed meanwhile; try again.")
    return _invalid_value_problem(e)


_LEDGER_ERRORS = (
    UnknownTransactionError,
    NegativeHoldingError,
    ConcurrentChangeError,
    InvalidValueError,
)
_LEDGER_RESPONSES: dict[int | str, dict[str, Any]] = {
    404: {"model": ProblemDetails, "description": "No such transaction"},
    409: {"model": ProblemDetails, "description": "Another change to the ledger won the race"},
    422: {
        "model": NegativeHoldingProblem | ValidationProblem,
        "description": "Invalid values, a changed type or Symbol, or a negative holding",
    },
}


@router.put("/{transaction_id}", responses=_LEDGER_RESPONSES)
async def edit_transaction(
    transaction_id: UUID,
    body: TransactionRequest,
    command: Annotated[EditTransaction, Depends(_edit)],
) -> TransactionResponse:
    """Change a Transaction's date, quantity, price, fees or amount. Its type and Symbol are
    fixed: delete it and add another instead."""
    try:
        tx = await command(EditTransactionCommand(transaction_id, _command(body)))
    except _LEDGER_ERRORS as e:
        raise _ledger_problem(e) from e
    return TransactionResponse.of(tx)


@router.delete(
    "/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_LEDGER_RESPONSES
)
async def delete_transaction(
    transaction_id: UUID, command: Annotated[DeleteTransaction, Depends(_delete)]
) -> None:
    """Delete a Transaction; refused if a later sell needs its shares."""
    try:
        await command(transaction_id)
    except _LEDGER_ERRORS as e:
        raise _ledger_problem(e) from e

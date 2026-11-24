"""HTTP adapter of the portfolio module: record a Transaction by hand."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.platform.database import DbSession
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.problems import (
    ProblemDetails,
    ProblemError,
    ValidationProblem,
    validation_problem,
)
from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.portfolio.adapters.outbound.symbol_catalog import MarketdataSymbolCatalog
from app.portfolio.application.commands.record_transaction import (
    RecordTransaction,
    RecordTransactionCommand,
)
from app.portfolio.application.errors import ConcurrentChangeError, SymbolNotTrackedError
from app.portfolio.domain.errors import NegativeHoldingError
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
        raise ProblemError(422, str(e)) from e
    except ConcurrentChangeError as e:
        raise ProblemError(409, "The ledger changed meanwhile; try again.") from e
    return TransactionResponse.of(tx)

"""HTTP adapter of the portfolio module: the import session (upload, preview, cancel)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict

from app.platform.database import DbSession
from app.platform.problems import ProblemDetails, ProblemError
from app.portfolio.adapters.outbound.imports import SqlImportRepository
from app.portfolio.application.commands.import_session import (
    CancelImport,
    CreateImport,
    ImportPreview,
    ShowImport,
)
from app.portfolio.application.errors import ImportNotFoundError, UnrecognisedFormatError
from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.imports import ImportFormat, ParsedRow, RowKind
from app.portfolio.domain.transaction import TransactionSource

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/imports", tags=["imports"])

MAX_CONTENT_BYTES = 5 * 1024 * 1024


class CreateImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str
    content: str
    """The file as text, up to 5 MB. Parsed and dropped; never stored or logged."""


class ParsedProductResponse(BaseModel):
    name: str
    isin: str
    exchange_code: str
    currency: str


class ParsedRowResponse(BaseModel):
    kind: RowKind
    trade_date: date
    product: ParsedProductResponse | None
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal
    fees: Decimal
    currency: str
    """The currency of price, amount and fees."""
    fingerprint: str
    source: TransactionSource

    @classmethod
    def of(cls, r: ParsedRow) -> ParsedRowResponse:
        product = None
        if r.product is not None:
            p = r.product
            product = ParsedProductResponse(
                name=p.name, isin=p.isin, exchange_code=p.exchange_code, currency=p.currency.code
            )
        return cls(
            kind=r.kind,
            trade_date=r.trade_date,
            product=product,
            quantity=r.quantity,
            price=None if r.price is None else r.price.amount,
            amount=r.amount.amount,
            fees=r.fees.amount,
            currency=r.amount.currency.code,
            fingerprint=r.fingerprint,
            source=r.source,
        )


class IgnoredRowResponse(BaseModel):
    line: int
    reason: str


class RowErrorResponse(BaseModel):
    line: int
    reason: str


class ImportCounts(BaseModel):
    rows: int
    ignored: int
    errors: int


class ImportPreviewResponse(BaseModel):
    id: UUID
    format: ImportFormat
    rows: list[ParsedRowResponse]
    ignored: list[IgnoredRowResponse]
    errors: list[RowErrorResponse]
    counts: ImportCounts
    can_confirm: bool
    reasons: list[str]
    """Why `can_confirm` is false."""
    created_at: datetime
    expires_at: datetime

    @classmethod
    def of(cls, p: ImportPreview) -> ImportPreviewResponse:
        return cls(
            id=p.import_id,
            format=p.format,
            rows=[ParsedRowResponse.of(r) for r in p.rows],
            ignored=[IgnoredRowResponse(line=i.line, reason=i.reason) for i in p.ignored],
            errors=[RowErrorResponse(line=e.line, reason=e.reason) for e in p.errors],
            counts=ImportCounts(rows=p.row_count, ignored=p.ignored_count, errors=p.error_count),
            can_confirm=p.can_confirm,
            reasons=list(p.reasons),
            created_at=p.created_at,
            expires_at=p.expires_at,
        )


def _create(request: Request, session: DbSession) -> CreateImport:
    return CreateImport(
        request.app.state.statement_parsers,
        SqlImportRepository(session),
        request.app.state.clock,
        request.app.state.ids,
    )


def _show(request: Request, session: DbSession) -> ShowImport:
    return ShowImport(SqlImportRepository(session), request.app.state.clock)


def _cancel(request: Request, session: DbSession) -> CancelImport:
    return CancelImport(SqlImportRepository(session), request.app.state.clock)


def _refusal(e: Exception) -> ProblemError:
    if isinstance(e, UnrecognisedFormatError):
        return ProblemError(
            422,
            "The file is not in a supported broker export format.",
            type="unrecognised-format",
        )
    if isinstance(e, ImportExpiredError):
        return ProblemError(
            410, "This import has expired; upload the file again.", type="import-expired"
        )
    if isinstance(e, ImportNotFoundError):
        return ProblemError(404, "No such import.")
    raise e


_REFUSALS = (UnrecognisedFormatError, ImportExpiredError, ImportNotFoundError)

_RESPONSES: dict[int | str, dict[str, object]] = {
    404: {"model": ProblemDetails, "description": "No such import"},
    410: {"model": ProblemDetails, "description": "The import has expired"},
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        413: {"model": ProblemDetails, "description": "The file is over 5 MB"},
        422: {"model": ProblemDetails, "description": "Invalid body or unrecognised format"},
    },
)
async def create_import(
    body: CreateImportRequest, command: Annotated[CreateImport, Depends(_create)]
) -> ImportPreviewResponse:
    """Detect the format of an uploaded file, parse it and answer the preview. Stores the parsed
    rows only."""
    if len(body.content.encode()) > MAX_CONTENT_BYTES:
        raise ProblemError(413, "The file is over the 5 MB limit.")
    try:
        return ImportPreviewResponse.of(await command(body.filename, body.content))
    except _REFUSALS as e:
        raise _refusal(e) from e


@router.get("/{import_id}", responses=_RESPONSES)
async def get_import(
    import_id: UUID, command: Annotated[ShowImport, Depends(_show)]
) -> ImportPreviewResponse:
    """The preview of an import."""
    try:
        return ImportPreviewResponse.of(await command(import_id))
    except _REFUSALS as e:
        raise _refusal(e) from e


@router.delete("/{import_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_RESPONSES)
async def cancel_import(
    import_id: UUID, command: Annotated[CancelImport, Depends(_cancel)]
) -> None:
    """Cancel: delete the import; nothing else changes."""
    try:
        await command(import_id)
    except _REFUSALS as e:
        raise _refusal(e) from e

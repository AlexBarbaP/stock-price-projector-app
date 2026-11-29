"""HTTP adapter of the portfolio module: the import session (upload, preview, match, confirm,
cancel)."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict

from app.marketdata.application.api import venue_name
from app.platform.database import DbSession
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.problems import ProblemDetails, ProblemError
from app.platform.symbol_lock import SqlSymbolLock
from app.portfolio.adapters.outbound.imported_references import SqlImportedReferences
from app.portfolio.adapters.outbound.imports import SqlImportRepository
from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.portfolio.adapters.outbound.listing_finder import MarketdataListingFinder
from app.portfolio.adapters.outbound.product_mappings import SqlProductMappingRepository
from app.portfolio.adapters.outbound.suggest_units import SqlSuggestUnits
from app.portfolio.adapters.outbound.symbol_catalog import MarketdataSymbolCatalog
from app.portfolio.adapters.outbound.symbol_lookup import MarketdataSymbolLookup
from app.portfolio.application.commands.confirm_import import ConfirmImport, ConfirmResult
from app.portfolio.application.commands.import_session import (
    CancelImport,
    CreateImport,
    ImportPreview,
    ShowImport,
)
from app.portfolio.application.commands.match_product import SetProductMatch
from app.portfolio.application.errors import (
    ConcurrentChangeError,
    DuplicateTransactionError,
    ImportNotConfirmableError,
    ImportNotFoundError,
    ProductMatchRefusedError,
    ProductNotFoundError,
    SymbolNotTrackedError,
    UnrecognisedFormatError,
)
from app.portfolio.application.import_review import ImportReviewer
from app.portfolio.application.product_matcher import ProductMatcher
from app.portfolio.application.suggest_listings import SuggestListings
from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.imports import (
    ImportBlocker,
    ImportFormat,
    ImportStep,
    ParsedRow,
    ProductCounts,
    RowKind,
    RowStatus,
)
from app.portfolio.domain.product_matching import (
    Candidate,
    Listing,
    ListingSuggestion,
    MatchCounts,
    MatchState,
    ProductMatch,
)
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.symbol_id import SymbolId

MAX_CONTENT_BYTES = 5 * 1024 * 1024
MAX_BODY_BYTES = 6 * MAX_CONTENT_BYTES + 1024 * 1024
"""The largest JSON body that can hold a file within the limit: JSON escapes a byte to at most
six (`\\u0000`), plus room for the filename. A larger declared body is refused unread."""


class _BoundedBodyRoute(APIRoute):
    """Answers 413 from the declared Content-Length before the body is read and parsed; the
    exact 5 MB check on the file still runs once it is."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def bounded(request: Request) -> Response:
            declared = request.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > MAX_BODY_BYTES:
                raise _too_large()
            return await handler(request)

        return bounded


def _too_large() -> ProblemError:
    return ProblemError(413, "The file is over the 5 MB limit.")


# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/imports", tags=["imports"], route_class=_BoundedBodyRoute)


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
    """The currency of price and amount."""
    fees_currency: str
    """The currency of the fees: DEGIRO charges EUR fees on a trade in another currency."""
    fingerprint: str
    source: TransactionSource
    line: int
    """The file line, from 1, header included."""
    status: RowStatus
    """`new` rows are written by confirm; `duplicate` rows are already stored and skipped."""
    imported_on: date | None
    """For a duplicate, the date (Europe/Amsterdam) its stored Transaction was imported; null
    for a new row, a repeat of an earlier row of this file, or a Transaction recorded before
    the app kept that date."""

    @classmethod
    def of(cls, r: ParsedRow, status: RowStatus, imported_on: date | None) -> ParsedRowResponse:
        product = None
        if r.product is not None:
            p = r.product
            product = ParsedProductResponse(
                name=p.name,
                isin=p.isin.value,
                exchange_code=p.exchange_code,
                currency=p.currency.code,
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
            fees_currency=r.fees.currency.code,
            fingerprint=r.fingerprint,
            source=r.source,
            line=r.line,
            status=status,
            imported_on=imported_on,
        )


class IgnoredRowResponse(BaseModel):
    line: int
    reason: str


class RowErrorResponse(BaseModel):
    line: int
    reason: str
    raw: str | None
    """The line as found in the file (at most 1,000 characters); null when the line is past
    the end of the file."""


class CandidateResponse(BaseModel):
    symbol_id: UUID
    ticker: str
    name: str
    exchange: str
    exchange_name: str
    currency: str

    @classmethod
    def of(cls, c: Candidate) -> CandidateResponse:
        return cls(
            symbol_id=c.symbol_id.value,
            ticker=c.ticker,
            name=c.name,
            exchange=c.exchange,
            exchange_name=venue_name(c.exchange),
            currency=c.currency.code,
        )


class ProductMatchResponse(BaseModel):
    key: str
    """Identifies the product in this import; the `product_key` of the match endpoint."""
    name: str
    isin: str
    exchange_code: str
    currency: str
    state: MatchState
    symbol_id: UUID | None
    candidates: list[CandidateResponse]
    """The tracked Symbols with the product's ISIN."""
    reason: str | None
    listing: CandidateResponse | None
    """The chosen listing: the candidate of the matched Symbol; null until matched."""
    transaction_count: int
    """The product's parsed rows in this import."""
    new_count: int
    """Of those, the rows confirm writes."""
    duplicate_count: int
    """Of those, the rows skipped as duplicates."""

    @classmethod
    def of(cls, m: ProductMatch, counts: ProductCounts) -> ProductMatchResponse:
        p = m.item.product
        return cls(
            key=m.item.product_key,
            name=p.name,
            isin=p.isin.value,
            exchange_code=p.exchange_code,
            currency=p.currency.code,
            state=m.state,
            symbol_id=None if m.symbol_id is None else m.symbol_id.value,
            candidates=[CandidateResponse.of(c) for c in m.candidates],
            reason=m.reason,
            listing=None if m.listing is None else CandidateResponse.of(m.listing),
            transaction_count=counts.transactions,
            new_count=counts.new,
            duplicate_count=counts.duplicate,
        )


class ListingResponse(BaseModel):
    isin: str
    exchange: str
    exchange_name: str
    ticker: str
    name: str
    currency: str

    @classmethod
    def of(cls, item: Listing) -> ListingResponse:
        return cls(
            isin=item.isin,
            exchange=item.exchange,
            exchange_name=venue_name(item.exchange),
            ticker=item.ticker,
            name=item.name,
            currency=item.currency.code,
        )


class ListingSuggestionResponse(BaseModel):
    key: str
    """The product's `key` in the preview."""
    suggestion: ListingResponse | None
    """The listing to add (with `POST /symbols`); None when there is no single EUR listing."""
    reason: str | None
    """Why there is no suggestion."""

    @classmethod
    def of(cls, s: ListingSuggestion) -> ListingSuggestionResponse:
        return cls(
            key=s.product_key,
            suggestion=None if s.listing is None else ListingResponse.of(s.listing),
            reason=s.reason,
        )


class ImportSuggestionsResponse(BaseModel):
    products: list[ListingSuggestionResponse]
    """One per `missing` product, in preview order."""


class SetProductMatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol_id: UUID


class ImportCounts(BaseModel):
    rows: int
    """Every parsed row: `new` + `duplicate`."""
    new: int
    duplicate: int
    without_product_new: int
    """The `new` rows that belong to no Product (an account fee): the rows of `products` plus
    these add up to `new`."""
    without_product_duplicate: int
    ignored: int
    errors: int
    """Unreadable rows."""
    lines: int
    """Every data line the parser read: parsed + ignored + unreadable."""


class MatchCountsResponse(BaseModel):
    """The Products counted by match state."""

    total: int
    matched: int
    ambiguous: int
    missing: int
    non_eur: int
    unresolved: int
    """Every Product not matched."""

    @classmethod
    def of(cls, c: MatchCounts) -> MatchCountsResponse:
        return cls(
            total=c.total,
            matched=c.matched,
            ambiguous=c.ambiguous,
            missing=c.missing,
            non_eur=c.non_eur,
            unresolved=c.unresolved,
        )


class ImportBlockerResponse(BaseModel):
    """One reason confirm is refused, and the step that resolves it."""

    step: ImportStep
    reason: str
    product_key: str | None
    """The product's `key` when the reason is about one product."""

    @classmethod
    def of(cls, b: ImportBlocker) -> ImportBlockerResponse:
        return cls(step=b.step, reason=b.reason, product_key=b.product_key)


class ImportPreviewResponse(BaseModel):
    id: UUID
    format: ImportFormat
    rows: list[ParsedRowResponse]
    ignored: list[IgnoredRowResponse]
    errors: list[RowErrorResponse]
    products: list[ProductMatchResponse]
    counts: ImportCounts
    match_counts: MatchCountsResponse
    can_confirm: bool
    reasons: list[str]
    """Why `can_confirm` is false."""
    blockers: list[ImportBlockerResponse]
    """The same reasons, in the same order, each with the step that resolves it."""
    created_at: datetime
    expires_at: datetime

    @classmethod
    def of(cls, p: ImportPreview) -> ImportPreviewResponse:
        return cls(
            id=p.import_id,
            format=p.format,
            rows=[
                ParsedRowResponse.of(r, status, on)
                for r, status, on in zip(p.rows, p.statuses, p.imported_on, strict=True)
            ],
            ignored=[IgnoredRowResponse(line=i.line, reason=i.reason) for i in p.ignored],
            errors=[RowErrorResponse(line=e.line, reason=e.reason, raw=e.raw) for e in p.errors],
            products=[
                ProductMatchResponse.of(m, p.product_counts[m.item.product_key]) for m in p.products
            ],
            counts=ImportCounts(
                rows=p.row_count,
                new=p.new_count,
                duplicate=p.duplicate_count,
                without_product_new=p.without_product.new,
                without_product_duplicate=p.without_product.duplicate,
                ignored=p.ignored_count,
                errors=p.error_count,
                lines=p.line_count,
            ),
            match_counts=MatchCountsResponse.of(p.match_counts),
            can_confirm=p.can_confirm,
            reasons=list(p.reasons),
            blockers=[ImportBlockerResponse.of(b) for b in p.blockers],
            created_at=p.created_at,
            expires_at=p.expires_at,
        )


class ImportConfirmed(BaseModel):
    written: int
    """New rows written as Transactions."""
    skipped: int
    """Duplicate rows, already stored."""

    @classmethod
    def of(cls, r: ConfirmResult) -> ImportConfirmed:
        return cls(written=r.written, skipped=r.skipped)


class UnrecognisedFormatProblem(ProblemDetails):
    """No supported format claims the file; nothing was stored."""

    closest_format: ImportFormat | None
    """The format whose header the file comes nearest to; null when several formats claim it."""
    missing_columns: list[str]
    """That format's header columns not found in the file's header row, as its export writes
    them; empty when several formats claim it."""


class ImportNotConfirmableProblem(ProblemDetails):
    """Confirm refused; nothing was written."""

    reasons: list[str]
    rows: list[int]
    """Positions in the preview's `rows` (from 1) a ledger or transaction rule refused."""


def _reviewer(request: Request, session: DbSession) -> ImportReviewer:
    return ImportReviewer(
        ProductMatcher(
            request.app.state.statement_parsers,
            MarketdataSymbolLookup(request.app.state.marketdata_api),
            SqlProductMappingRepository(session),
        ),
        SqlImportedReferences(session),
    )


def _create(request: Request, session: DbSession) -> CreateImport:
    return CreateImport(
        request.app.state.statement_parsers,
        SqlImportRepository(session),
        request.app.state.clock,
        request.app.state.ids,
        _reviewer(request, session),
    )


def _show(request: Request, session: DbSession) -> ShowImport:
    return ShowImport(
        SqlImportRepository(session), request.app.state.clock, _reviewer(request, session)
    )


def _suggest(request: Request) -> SuggestListings:
    # Its own short transaction: the provider is never called inside one (ADR 0027).
    state = request.app.state
    parsers = state.statement_parsers
    return SuggestListings(
        SqlSuggestUnits(
            state.session_factory, parsers, MarketdataSymbolLookup(state.marketdata_api)
        ),
        state.clock,
        parsers,
        MarketdataListingFinder(request.app.state.marketdata_api),
    )


def _set_match(request: Request, session: DbSession) -> SetProductMatch:
    return SetProductMatch(
        SqlImportRepository(session),
        MarketdataSymbolLookup(request.app.state.marketdata_api),
        SqlProductMappingRepository(session),
        _reviewer(request, session),
        request.app.state.clock,
    )


def _confirm(request: Request, session: DbSession) -> ConfirmImport:
    return ConfirmImport(
        SqlImportRepository(session),
        _reviewer(request, session),
        SqlLedgerRepository(session, request.app.state.clock),
        MarketdataSymbolCatalog(request.app.state.marketdata_api),
        OutboxEventPublisher(session, "portfolio", request.app.state.dispatcher.wake),
        request.app.state.clock,
        request.app.state.ids,
        SqlSymbolLock(session),
    )


def _cancel(request: Request, session: DbSession) -> CancelImport:
    return CancelImport(SqlImportRepository(session), request.app.state.clock)


def _refusal(e: Exception) -> ProblemError:
    if isinstance(e, UnrecognisedFormatError):
        return ProblemError(
            422,
            "The file is not in a supported broker export format.",
            type="unrecognised-format",
            closest_format=None if e.closest_format is None else e.closest_format.value,
            missing_columns=list(e.missing_columns),
        )
    if isinstance(e, ImportExpiredError):
        return ProblemError(
            410, "This import has expired; upload the file again.", type="import-expired"
        )
    if isinstance(e, ImportNotFoundError):
        return ProblemError(404, "No such import.")
    if isinstance(e, ProductNotFoundError):
        return ProblemError(404, "No such product in this import.")
    if isinstance(e, SymbolNotTrackedError):
        return ProblemError(422, "That Symbol is not tracked.", type="symbol-not-tracked")
    if isinstance(e, ProductMatchRefusedError):
        return ProblemError(422, e.reason, type="product-match-refused")
    if isinstance(e, ImportNotConfirmableError):
        return ProblemError(
            409,
            "This import can't be confirmed; nothing was written.",
            type="import-not-confirmable",
            reasons=list(e.reasons),
            rows=list(e.rows),
        )
    if isinstance(e, ConcurrentChangeError | DuplicateTransactionError):
        return ProblemError(409, "The wallet changed meanwhile; nothing was written. Try again.")
    raise e


_REFUSALS = (
    UnrecognisedFormatError,
    ImportExpiredError,
    ImportNotFoundError,
    ProductNotFoundError,
    SymbolNotTrackedError,
    ProductMatchRefusedError,
    ImportNotConfirmableError,
    ConcurrentChangeError,
    DuplicateTransactionError,
)

_RESPONSES: dict[int | str, dict[str, object]] = {
    404: {"model": ProblemDetails, "description": "No such import"},
    410: {"model": ProblemDetails, "description": "The import has expired"},
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        413: {"model": ProblemDetails, "description": "The file is over 5 MB"},
        422: {
            "model": UnrecognisedFormatProblem | ProblemDetails,
            "description": "Unrecognised format (with the missing columns), or an invalid body",
        },
    },
)
async def create_import(
    body: CreateImportRequest, command: Annotated[CreateImport, Depends(_create)]
) -> ImportPreviewResponse:
    """Detect the format of an uploaded file, parse it and answer the preview. Stores the parsed
    rows only."""
    if len(body.content.encode()) > MAX_CONTENT_BYTES:
        raise _too_large()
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


@router.get("/{import_id}/suggestions", responses=_RESPONSES)
async def suggest_listings(
    import_id: UUID, query: Annotated[SuggestListings, Depends(_suggest)]
) -> ImportSuggestionsResponse:
    """The listing each missing product most likely is: the single EUR listing of its ISIN on
    its exchange, found at the market data provider. Asks the provider; call on demand."""
    try:
        return ImportSuggestionsResponse(
            products=[ListingSuggestionResponse.of(s) for s in await query(import_id)]
        )
    except _REFUSALS as e:
        raise _refusal(e) from e


@router.put(
    # `:path`: a broker exchange code may hold a "/", which arrives decoded as %2F is.
    "/{import_id}/products/{product_key:path}",
    responses={
        **_RESPONSES,
        422: {"model": ProblemDetails, "description": "The Symbol can't be this product"},
    },
)
async def set_product_match(
    import_id: UUID,
    product_key: str,
    body: SetProductMatchRequest,
    command: Annotated[SetProductMatch, Depends(_set_match)],
) -> ImportPreviewResponse:
    """Set the Symbol of a product and remember the choice for later imports."""
    try:
        return ImportPreviewResponse.of(
            await command(import_id, product_key, SymbolId(body.symbol_id))
        )
    except _REFUSALS as e:
        raise _refusal(e) from e


@router.post(
    "/{import_id}/confirm",
    responses={
        **_RESPONSES,
        409: {
            "model": ImportNotConfirmableProblem | ProblemDetails,
            "description": "Not confirmable (with the reasons and rows), or a racing change",
        },
    },
)
async def confirm_import(
    import_id: UUID, command: Annotated[ConfirmImport, Depends(_confirm)]
) -> ImportConfirmed:
    """Write every new row as a Transaction in one unit of work, publish one
    `TransactionsImported` event and delete the import; or write nothing."""
    try:
        return ImportConfirmed.of(await command(import_id))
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

"""HTTP adapter of the marketdata module: Symbols, their prices and quotes."""

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field

from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.adapters.outbound.quote_units import SqlQuoteUnits
from app.marketdata.adapters.outbound.quotes import SqlPriceReader, SqlQuoteStore
from app.marketdata.adapters.outbound.symbol_reader import SqlSymbolReader
from app.marketdata.adapters.outbound.symbol_units import SqlSymbolReadUnits, SqlSymbolUnits
from app.marketdata.adapters.outbound.symbol_usage import PortfolioSymbolUsage
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.commands.add_symbol import AddSymbol
from app.marketdata.application.commands.refresh_quote import (
    QuoteRefresh,
    RefreshAllQuotes,
    RefreshQuote,
)
from app.marketdata.application.commands.remove_symbol import RemoveSymbol
from app.marketdata.application.errors import (
    InvalidCursorError,
    ListingMismatchError,
    ProviderError,
    ProviderUnavailableError,
    SymbolAlreadyAddedError,
    SymbolInUseError,
    SymbolNotFoundError,
)
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.application.queries.get_price_series import GetPriceSeries
from app.marketdata.application.queries.get_symbol import GetSymbol
from app.marketdata.application.queries.latest_prices import GetLatestPrices
from app.marketdata.application.queries.list_symbols import ListSymbols
from app.marketdata.application.queries.search_symbols import SearchSymbols
from app.marketdata.application.queries.views import (
    ListingView,
    PriceSeriesView,
    QuoteRefreshView,
    SymbolView,
    latest_price_view,
)
from app.marketdata.domain.errors import NonEurListingError
from app.platform.database import DbSession
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, CursorPage
from app.platform.problems import (
    ProblemDetails,
    ProblemError,
    ValidationProblem,
    invalid_cursor_problem,
    validation_problem,
)
from app.platform.symbol_lock import SqlSymbolLock
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/symbols", tags=["symbols"])


def get_market_data_provider(request: Request) -> MarketDataProvider:
    """The one provider on `app.state`, shared with the scheduled jobs (ticket 03 wires Yahoo).
    Tests override this dependency."""
    provider: MarketDataProvider | None = request.app.state.market_data_provider
    if provider is None:
        raise ProblemError(503, "No market data provider is configured.")
    return provider


class AddSymbolRequest(BaseModel):
    isin: str = Field(min_length=1)
    exchange: str = Field(min_length=1)
    ticker: str = Field(min_length=1)


def _units(request: Request) -> SqlSymbolUnits:
    state = request.app.state
    return SqlSymbolUnits(state.session_factory, state.dispatcher.wake)


def _add(
    request: Request,
    provider: Annotated[MarketDataProvider, Depends(get_market_data_provider)],
) -> AddSymbol:
    # Its own short transactions: the provider is never called inside one (ADR 0027).
    return AddSymbol(
        provider,
        _units(request),
        request.app.state.clock,
        request.app.state.ids,
    )


def _latest(request: Request, session: DbSession) -> GetLatestPrices:
    return GetLatestPrices(SqlPriceReader(session), request.app.state.clock)


def _remove(request: Request, session: DbSession) -> RemoveSymbol:
    return RemoveSymbol(
        SqlSymbolRepository(session),
        SqlPriceStore(session),
        SqlQuoteStore(session),
        OutboxEventPublisher(session, "marketdata", request.app.state.dispatcher.wake),
        request.app.state.clock,
        request.app.state.ids,
        PortfolioSymbolUsage(request.app.state.portfolio_api),
        SqlSymbolLock(session),
    )


def _list(session: DbSession, latest: Annotated[GetLatestPrices, Depends(_latest)]) -> ListSymbols:
    return ListSymbols(SqlSymbolReader(session), latest, SqlPriceReader(session))


def _get(session: DbSession, latest: Annotated[GetLatestPrices, Depends(_latest)]) -> GetSymbol:
    return GetSymbol(SqlSymbolReader(session), latest)


def _refresh_quote(
    request: Request,
    provider: Annotated[MarketDataProvider, Depends(get_market_data_provider)],
) -> RefreshQuote:
    # Its own short transactions: the provider is never called inside one (ADR 0027).
    state = request.app.state
    return RefreshQuote(provider, SqlQuoteUnits(state.session_factory), state.clock)


def _refresh_all_quotes(
    request: Request,
    provider: Annotated[MarketDataProvider, Depends(get_market_data_provider)],
) -> RefreshAllQuotes:
    state = request.app.state
    return RefreshAllQuotes(provider, SqlQuoteUnits(state.session_factory), state.clock)


def _refresh_view(refresh: QuoteRefresh) -> QuoteRefreshView:
    return QuoteRefreshView(
        symbol_id=refresh.symbol_id.value,
        latest_price=latest_price_view(refresh.latest),
        stale=refresh.stale,
    )


def _search(
    request: Request,
    provider: Annotated[MarketDataProvider, Depends(get_market_data_provider)],
) -> SearchSymbols:
    return SearchSymbols(provider, SqlSymbolReadUnits(request.app.state.session_factory))


def _series(request: Request, session: DbSession) -> GetPriceSeries:
    return GetPriceSeries(SqlSymbolReader(session), SqlPriceStore(session), request.app.state.clock)


def _not_found() -> ProblemError:
    return ProblemError(404, "Symbol not found.")


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"model": ProblemDetails, "description": "The listing is already added"},
        422: {"model": ValidationProblem, "description": "Invalid input or a non-EUR listing"},
        502: {
            "model": ProblemDetails,
            "description": "The provider could not answer or returned a different listing",
        },
        503: {"model": ProblemDetails, "description": "The provider is unavailable"},
    },
)
async def add_symbol(
    request: Request,
    body: AddSymbolRequest,
    response: Response,
    command: Annotated[AddSymbol, Depends(_add)],
) -> SymbolView:
    """Re-resolve the listing at the provider and add it as a Symbol (EUR listings only)."""
    try:
        isin = ISIN(body.isin)
    except InvalidValueError as e:
        raise validation_problem("isin", "Not a valid ISIN.", "isin") from e
    try:
        symbol = await command(isin, body.exchange, body.ticker)
    except NonEurListingError as e:
        raise ProblemError(422, str(e)) from e
    except SymbolAlreadyAddedError as e:
        raise ProblemError(409, "This listing is already added.") from e
    except ProviderUnavailableError as e:
        raise ProblemError(503, "The market data provider is unavailable.") from e
    except ListingMismatchError as e:
        raise ProblemError(502, "The market data provider returned a different listing.") from e
    except ProviderError as e:
        raise ProblemError(502, "The market data provider could not resolve the listing.") from e
    response.headers["Location"] = f"/api/v1/symbols/{symbol.symbol_id}"
    # Read in a transaction of its own: none is open while the provider answers.
    async with request.app.state.session_factory() as session, session.begin():
        return await _get(session, _latest(request, session))(symbol.symbol_id)


class SymbolListResponse(CursorPage[SymbolView]):
    prices_as_of: datetime | None = None
    """The oldest last-price time over all added Symbols; null when none has a price."""


@router.get(
    "",
    responses={422: {"model": ValidationProblem, "description": "Invalid cursor or limit"}},
)
async def list_symbols(
    query: Annotated[ListSymbols, Depends(_list)],
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> SymbolListResponse:
    """The added Symbols by name, with the oldest last-price time over all of them."""
    try:
        page = await query(cursor=cursor, limit=limit)
    except InvalidCursorError as e:
        raise invalid_cursor_problem() from e
    return SymbolListResponse(
        items=page.items, next_cursor=page.next_cursor, prices_as_of=page.prices_as_of
    )


@router.get(
    "/search",
    responses={
        422: {"model": ValidationProblem, "description": "The query is shorter than 2 characters"},
        503: {"model": ProblemDetails, "description": "The provider failed or is unavailable"},
    },
)
async def search_symbols(
    query: Annotated[SearchSymbols, Depends(_search)],
    q: Annotated[str, Query(min_length=2)],
) -> list[ListingView]:
    """Up to 20 provider listings by name, ticker or ISIN; the same ETF on two exchanges is two."""
    try:
        return await query(q)
    except ProviderError as e:  # includes ProviderUnavailableError; no stored fallback
        raise ProblemError(503, "Symbol search is unavailable right now.") from e


@router.post("/quotes/refresh")
async def refresh_all_quotes(
    command: Annotated[RefreshAllQuotes, Depends(_refresh_all_quotes)],
) -> list[QuoteRefreshView]:
    """Refresh every added Symbol's quote that is older than the minimum interval.

    A provider failure is not an error: the Symbol's stored price comes back with `stale: true`.
    """
    return [_refresh_view(refresh) for refresh in await command()]


@router.post(
    "/{symbol_id}/quote/refresh",
    responses={404: {"model": ProblemDetails, "description": "No such Symbol"}},
)
async def refresh_quote(
    symbol_id: UUID, command: Annotated[RefreshQuote, Depends(_refresh_quote)]
) -> QuoteRefreshView:
    """Refresh the quote unless the stored one is younger than the minimum interval.

    A provider failure is not an error: the stored price comes back with `stale: true`.
    """
    try:
        return _refresh_view(await command(SymbolId(symbol_id)))
    except SymbolNotFoundError as e:
        raise _not_found() from e


@router.get(
    "/{symbol_id}",
    responses={404: {"model": ProblemDetails, "description": "No such Symbol"}},
)
async def get_symbol(symbol_id: UUID, query: Annotated[GetSymbol, Depends(_get)]) -> SymbolView:
    try:
        return await query(SymbolId(symbol_id))
    except SymbolNotFoundError as e:
        raise _not_found() from e


@router.get(
    "/{symbol_id}/prices",
    responses={
        404: {"model": ProblemDetails, "description": "No such Symbol"},
        422: {"model": ValidationProblem, "description": "`from` is after `to`"},
    },
)
async def get_symbol_prices(
    symbol_id: UUID,
    query: Annotated[GetPriceSeries, Depends(_series)],
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
) -> PriceSeriesView:
    """Adjusted closes as two parallel arrays (`dates`, `closes`), sorted by date.

    The range is clamped to the Symbol's first trading date and today.
    """
    if from_ is not None and to is not None and from_ > to:
        raise ProblemError(
            422,
            "Request validation failed.",
            errors=[{"loc": ["query", "from"], "msg": "`from` is after `to`.", "type": "range"}],
        )
    try:
        return await query(SymbolId(symbol_id), from_, to)
    except SymbolNotFoundError as e:
        raise _not_found() from e


@router.delete(
    "/{symbol_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={
        404: {"model": ProblemDetails, "description": "No such Symbol"},
        409: {"model": ProblemDetails, "description": "The Symbol has Transactions"},
    },
)
async def remove_symbol(
    symbol_id: UUID, command: Annotated[RemoveSymbol, Depends(_remove)]
) -> Response:
    try:
        await command(SymbolId(symbol_id))
    except SymbolNotFoundError as e:
        raise _not_found() from e
    except SymbolInUseError as e:
        raise ProblemError(409, "This symbol has transactions and can't be removed") from e
    return Response(status_code=status.HTTP_204_NO_CONTENT)

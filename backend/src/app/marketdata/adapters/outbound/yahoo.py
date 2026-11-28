"""Yahoo Finance as the `MarketDataProvider` (the anti-corruption layer around `yfinance`).

Only this module imports `yfinance`: Yahoo's names, exchange codes and number types stop here and
the rest of the module sees `Listing`, `PriceBar` and `Quote`. `yfinance` is blocking, so each call
runs in a worker thread (a small dedicated pool, so a hung call cannot starve other `to_thread`
users) under a 10 second timeout. Each call also goes through `Resilience` (retries, circuit
breaker, daily request budget).

Yahoo gives no ISIN for a listing: `search` gets it from the query (an ISIN) or from yfinance's
lookup on markets.businessinsider.com; `resolve` checks the caller's ISIN against that lookup when
it can (an ISIN the lookup cannot confirm is trusted), and the exchange and currency.

Budget accounting is per provider round trip (decision 08): every `yfinance` call through
`Resilience` spends one budget call, so a name or ticker search costs one call for the quote list
plus up to two per result (ISIN check and chart metadata), not one per search. A ticker the ISIN
check cannot confirm costs three more (the same-name rule, `_isin_by_name`). An ISIN search adds the
name follow-up: one more search plus one chart call per candidate it keeps looking at, at most
`MAX_SEARCH_RESULTS` in all (ADR 0042).

Exchange codes: Yahoo's European codes are mapped to ISO 10383 MICs (`XAMS`, `XETR`, ...); any
code not in the table, such as the US `NMS`/`NYQ`, passes through as Yahoo spells it.
"""

import asyncio
import math
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

# yfinance prefers `curl_cffi` for its HTTP. The plain `requests` backend (a documented switch,
# read when yfinance is imported, so it cannot wait for a call) is what the recorded-response
# tests can intercept.
os.environ.setdefault("YF_DISABLE_CURL_CFFI", "1")

import requests
import yfinance  # pyright: ignore[reportMissingTypeStubs]

from app.marketdata.adapters.outbound.resilience import Resilience
from app.marketdata.application.errors import (
    ListingMismatchError,
    ProviderError,
    ProviderUnavailableError,
)
from app.marketdata.domain.listing import Listing
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.shared_kernel.clock import Clock
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import from_model_float, round_price

yf: Any = yfinance  # untyped library: one `Any` boundary, mapped to domain types below

CALL_TIMEOUT_SECONDS = 10
MAX_SEARCH_RESULTS = 20
MAX_ENRICHED_RESULTS = MAX_SEARCH_RESULTS  # each result costs an ISIN lookup and a chart call
SEARCH_CONCURRENCY = 4
# `wait_for` stops waiting for a hung call but cannot stop its thread, so provider calls get their
# own workers: hung calls can fill this pool, never the default executor.
_EXECUTOR = ThreadPoolExecutor(max_workers=8, thread_name_prefix="marketdata-provider")
_LISTED_TYPES = frozenset({"ETF", "EQUITY"})

# Yahoo's exchange codes to ISO 10383 market identifier codes. Only the European codes are mapped;
# any other code (for example the US `NMS`) passes through as Yahoo spells it.
_EXCHANGE_MICS = {
    "AMS": "XAMS",
    "BRU": "XBRU",
    "CPH": "XCSE",
    "EBS": "XSWX",
    "FRA": "XFRA",
    "GER": "XETR",
    "HEL": "XHEL",
    "ISE": "XDUB",
    "LIS": "XLIS",
    "LSE": "XLON",
    "MCE": "XMAD",
    "MIL": "XMIL",
    "OSL": "XOSL",
    "PAR": "XPAR",
    "STO": "XSTO",
    "STU": "XSTU",
    "VIE": "XWBO",
}

# Yahoo quotes some listings in the minor unit: pence (GBp) and South African cents (ZAc).
_MINOR_UNITS = {"GBp": ("GBP", Decimal(100)), "ZAc": ("ZAR", Decimal(100))}

_UNAVAILABLE: tuple[type[BaseException], ...] = (
    requests.ConnectionError,
    requests.Timeout,
    yf.exceptions.YFRateLimitError,
)


def _exchange(code: object) -> str:
    text = str(code or "").upper()
    return _EXCHANGE_MICS.get(text, text)


async def _call[T](fn: Callable[[], T]) -> T:
    """Run a blocking `yfinance` call off the event loop; every failure becomes a port error."""
    try:
        loop = asyncio.get_running_loop()
        return await asyncio.wait_for(loop.run_in_executor(_EXECUTOR, fn), CALL_TIMEOUT_SECONDS)
    except ProviderError:
        raise
    except (TimeoutError, *_UNAVAILABLE) as e:
        raise ProviderUnavailableError("The market data provider did not answer in time.") from e
    except Exception as e:
        if _caused_by_unavailable(e):
            raise ProviderUnavailableError("The market data provider cannot be reached.") from e
        raise ProviderError("The market data provider could not answer.") from e


def _caused_by_unavailable(error: BaseException) -> bool:
    """A transient network failure hidden behind a library bug.

    With the plain `requests` backend, yfinance's cookie fetch evaluates `except requests.exceptions
    .DNSError`, which only exists in `curl_cffi`: a connection failure there surfaces as an
    `AttributeError` whose `__context__` is the real, transient error.
    """
    cause = error.__context__
    return isinstance(error, AttributeError) and isinstance(cause, _UNAVAILABLE)


def _chart(ticker: str, **kwargs: Any) -> tuple[Any, dict[str, Any]]:
    """One chart call: the daily frame and the listing metadata that comes with it.

    Not auto-adjusted, so the frame keeps both of Yahoo's closes: `Close` (divided by later
    splits, but not by distributions) and `Adj Close`; `Stock Splits` holds each split's ratio.
    """
    tk = yf.Ticker(ticker)
    frame = tk.history(auto_adjust=False, timeout=CALL_TIMEOUT_SECONDS, **kwargs)
    return frame, dict(tk.get_history_metadata())


def _metadata(ticker: str) -> dict[str, Any]:
    return _chart(ticker, period="5d")[1]


def _search_quotes(query: str) -> list[dict[str, Any]]:
    found = yf.Search(
        query, max_results=MAX_SEARCH_RESULTS, news_count=0, timeout=CALL_TIMEOUT_SECONDS
    ).quotes
    return [q for q in found if q.get("quoteType") in _LISTED_TYPES and q.get("symbol")]


def _isin_listing(ticker: str) -> tuple[ISIN, list[str]] | None:
    """The ISIN `yfinance` finds for a ticker and the tickers Yahoo's ISIN search lists under it,
    or None when the lookup finds no ISIN. The lookup (markets.businessinsider.com) matches by
    name and is wrong for many European tickers: the listed tickers are what can confirm it."""
    try:
        isin = ISIN(str(yf.Ticker(ticker).get_isin()))  # "-" when nothing matched
    except InvalidValueError:
        return None
    return isin, [str(q["symbol"]) for q in _search_quotes(isin.value)]


def _isin_for(ticker: str) -> ISIN | None:
    """The ISIN `yfinance` finds for a ticker, or None.

    An ISIN counts only if Yahoo's own ISIN search lists this ticker under it.
    """
    found = _isin_listing(ticker)
    if found is None:
        return None
    isin, listed = found
    return isin if ticker in listed else None


_NO_BARS_REASONS = ("Invalid input - start date", "Data doesn't exist")


def _is_no_trading_day(cause: BaseException | None) -> bool:
    """True when yfinance says the range holds no bar (not a failure of Yahoo or the ticker).

    That is an empty chart, a start after today (Yahoo answers "Invalid input - start date ...") or
    Yahoo's "Data doesn't exist" for a range without a trading day. Faults are not: a missing
    payload (`debug_info` is None) and a reason-less error whose debug info carries a
    `status_code` (Yahoo's error body).
    """
    if not isinstance(cause, yf.exceptions.YFPricesMissingError):
        return False
    reason = getattr(cause, "yahoo_reason", None)
    if reason is not None:
        return str(reason).startswith(_NO_BARS_REASONS)
    debug_info = getattr(cause, "debug_info", None)
    if debug_info is None:
        return False
    # Yahoo gave no reason and no error body: yfinance saw a well-formed but empty chart (a
    # weekend or holiday). It words that case like a delisted ticker, which cannot be told apart
    # here, so a missing reason counts as "no bars"; a ticker that is truly gone fails `resolve`.
    return "status_code" not in str(debug_info)


def _currency(meta: dict[str, Any]) -> tuple[Currency, Decimal]:
    """The ISO currency of a listing and the divisor from Yahoo's quoted unit to it (pence: 100)."""
    raw = str(meta.get("currency"))
    code, divisor = _MINOR_UNITS.get(raw, (raw, Decimal(1)))
    try:
        return Currency(code), divisor
    except InvalidValueError as e:
        raise ProviderError("The listing has no usable currency.") from e


def _price(value: Any, divisor: Decimal) -> Decimal:
    return round_price(from_model_float(float(value)) / divisor)


def _is_missing(value: Any) -> bool:
    return value is None or math.isnan(float(value))


def _later_split_factors(splits: Any, stamps: list[Any]) -> dict[Any, Decimal]:
    """Per bar, the product of the ratios of the splits after its day: what undoes Yahoo's split
    adjustment of `Close`. A frame without a `Stock Splits` column has no splits."""
    ratios: dict[Any, Any] = {} if splits is None else dict(splits.items())
    factors: dict[Any, Decimal] = {}
    factor = Decimal(1)
    for stamp in sorted(stamps, reverse=True):
        factors[stamp] = factor
        ratio = ratios.get(stamp, 0.0)
        if ratio is not None and not _is_missing(ratio) and float(ratio) > 0:
            factor *= from_model_float(float(ratio))
    return factors


def _bars(frame: Any, divisor: Decimal) -> list[PriceBar]:
    """One bar per day with an Adjusted close; its Quoted close is `Close` with later splits
    undone (None where Yahoo has none). Both are in the major unit at price precision."""
    adjusted = {s: value for s, value in frame["Adj Close"].items() if not _is_missing(value)}
    closes = frame["Close"]
    splits = frame.get("Stock Splits")
    # Over every row of the chart, priced or not: a split on a row without a price (or after the
    # last priced one) still undoes Yahoo's adjustment of every earlier day.
    stamps = {*adjusted, *closes.keys(), *({} if splits is None else dict(splits.items()))}
    factors = _later_split_factors(splits, list(stamps))
    bars: list[PriceBar] = []
    for stamp, value in adjusted.items():
        close = closes.get(stamp)
        quoted = None
        if not _is_missing(close):
            quoted = round_price(from_model_float(float(close)) * factors[stamp] / divisor)
        bars.append(PriceBar(stamp.date(), _price(value, divisor), quoted))
    return bars


def _listings_of(outcomes: list[Listing | BaseException | None]) -> list[Listing]:
    """The listings among the lookups' outcomes. Raises when nothing could be looked up because
    the provider was unavailable (rather than say "no results"), or on an unexpected failure."""
    listings = [o for o in outcomes if isinstance(o, Listing)]
    failures = [o for o in outcomes if isinstance(o, ProviderUnavailableError)]
    if failures and not listings:
        raise failures[0]
    unexpected = [o for o in outcomes if isinstance(o, BaseException) and o not in failures]
    if unexpected:
        raise unexpected[0]
    return listings


def _normalised(name: str) -> str:
    return " ".join(name.lower().split())


def _first_trading_date(epoch_seconds: object) -> date | None:
    """Yahoo's `firstTradeDate` (seconds since the epoch) as a day; None when it gives none."""
    if not isinstance(epoch_seconds, int | float):
        return None
    try:
        return datetime.fromtimestamp(epoch_seconds, UTC).date()
    except OverflowError, OSError, ValueError:
        return None


def _listing(isin: ISIN, ticker: str, meta: dict[str, Any]) -> Listing:
    currency, _ = _currency(meta)
    name = str(meta.get("longName") or meta.get("shortName") or ticker)
    return Listing(
        isin,
        _exchange(meta.get("exchangeName")),
        ticker,
        name,
        currency,
        _first_trading_date(meta.get("firstTradeDate")),
    )


class YahooMarketDataProvider:
    def __init__(self, clock: Clock, resilience: Resilience) -> None:
        yf.config.debug.hide_exceptions = False  # failures raise, and map to `ProviderError`
        self._clock = clock
        self._resilience = resilience

    async def _call[T](self, fn: Callable[[], T]) -> T:
        """One provider round trip through the breaker, the budget and the retries."""
        return await self._resilience.run(lambda: _call(fn))

    async def search(self, query: str) -> list[Listing]:
        """Listings matching a name, ticker or ISIN, each with its ISIN, exchange and currency.

        An ISIN query is the ISIN of every result. For a name or ticker, the ISIN comes from
        `yfinance`'s ISIN lookup (markets.businessinsider.com, experimental); a result whose ISIN
        the lookup does not find is left out, because a Listing always has one.
        """
        text = query.strip()
        try:
            known: ISIN | None = ISIN(text.upper())
        except InvalidValueError:
            known = None
        quotes = await self._call(lambda: _search_quotes(known.value if known else text))
        gate = asyncio.Semaphore(SEARCH_CONCURRENCY)
        long_named: set[str] = set()  # tickers whose provider metadata carries a `longName`

        async def enrich(quote: dict[str, Any]) -> Listing | None:
            ticker = str(quote["symbol"])
            async with gate:
                try:
                    isin = known or await self._call(lambda: _isin_for(ticker))
                    if isin is None:
                        isin = await self._isin_by_name(ticker)
                    if isin is None:
                        return None
                    meta = await self._call(lambda: _metadata(ticker))
                    if meta.get("longName"):
                        long_named.add(ticker)
                    return _listing(isin, ticker, meta)
                except ProviderUnavailableError:
                    raise
                except ProviderError:
                    return None  # no ISIN found, or a listing Yahoo cannot price: not offered

        outcomes = await asyncio.gather(
            *(enrich(q) for q in quotes[:MAX_ENRICHED_RESULTS]), return_exceptions=True
        )
        listings = _listings_of(outcomes)
        if known and listings and listings[0].ticker in long_named:
            listings += await self._other_listings(known, listings)
        return listings[:MAX_SEARCH_RESULTS]

    async def _isin_by_name(self, ticker: str) -> ISIN | None:
        """The ISIN of a ticker Yahoo's ISIN search does not list: kept when its `longName` equals
        that of the listing the ISIN search does find (the same rule as `_other_listings`).

        Three more round trips (the lookup again, and the metadata of both tickers), only for a
        ticker the plain check could not confirm.
        """
        found = await self._call(lambda: _isin_listing(ticker))
        if found is None or not found[1]:
            return None
        isin, listed = found
        mine = _normalised(str((await self._call(lambda: _metadata(ticker))).get("longName") or ""))
        theirs = await self._call(lambda: _metadata(listed[0]))
        return isin if mine and mine == _normalised(str(theirs.get("longName") or "")) else None

    async def _other_listings(self, isin: ISIN, found: list[Listing]) -> list[Listing]:
        """The fund's other listings: a name search, keeping those with the same provider name.

        Yahoo's ISIN search returns one listing per fund (often London, USD), not the EUR ones.
        One extra search by the fund's name; a failure leaves the ISIN hits as they are. A
        different share class has a different name and is not kept. Only a `longName` counts: a
        short name is often truncated and can drop the share class.
        """
        name = _normalised(found[0].name)
        have = {x.ticker for x in found}
        try:
            quotes = await self._call(lambda: _search_quotes(found[0].name))
        except ProviderError:
            return []
        gate = asyncio.Semaphore(SEARCH_CONCURRENCY)

        async def same_fund(ticker: str) -> Listing | None:
            async with gate:
                try:
                    meta = await self._call(lambda: _metadata(ticker))
                    if _normalised(str(meta.get("longName") or "")) != name:
                        return None
                    return _listing(isin, ticker, meta)
                except ProviderError:
                    return None  # one bad candidate never fails the search

        tickers = list(dict.fromkeys(str(q["symbol"]) for q in quotes))
        room = max(MAX_SEARCH_RESULTS - len(found), 0)  # the rest would be cut anyway
        candidates = [t for t in tickers if t not in have][:room]
        extra = await asyncio.gather(*(same_fund(t) for t in candidates))
        return [x for x in extra if x is not None]

    async def resolve(self, isin: ISIN, exchange: str, ticker: str) -> Listing:
        listing = _listing(isin, ticker, await self._call(lambda: _metadata(ticker)))
        if listing.exchange != exchange:
            raise ProviderError("The provider lists this ticker on another exchange.")
        found = await self._call(lambda: _isin_for(ticker))
        if found is not None and found != isin:
            raise ListingMismatchError("The provider lists this ticker under another ISIN.")
        return listing

    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
        try:
            frame, meta = await self._call(lambda: _chart(ticker, start=from_day.isoformat()))
        except ProviderError as e:
            if _is_no_trading_day(e.__cause__):
                return []  # a weekday or holiday without a bar is skipped, not an error
            raise
        try:
            _, divisor = _currency(meta)
            return _bars(frame, divisor)
        except (KeyError, AttributeError, TypeError, ValueError) as e:
            raise ProviderError("The provider returned an unreadable price history.") from e

    async def quote(self, ticker: str) -> Quote:
        meta = await self._call(lambda: _metadata(ticker))
        try:
            currency, divisor = _currency(meta)
            price = _price(meta["regularMarketPrice"], divisor)
            as_of = _as_of(meta["regularMarketTime"])
        except (KeyError, TypeError, ValueError, InvalidValueError) as e:
            raise ProviderError("The provider returned no usable quote.") from e
        return Quote(Money(price, currency), as_of, self._clock.now())


def _as_of(value: object) -> datetime:
    if isinstance(value, datetime):
        return datetime.fromtimestamp(
            value.timestamp(), UTC
        )  # yfinance hands over a pandas Timestamp
    if isinstance(value, int):
        return datetime.fromtimestamp(value, UTC)
    raise TypeError("unusable quote time")

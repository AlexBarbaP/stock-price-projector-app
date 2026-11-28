"""Seam 2: the Yahoo adapter against recorded responses (never the live API).

Cassettes live in `tests/marketdata/cassettes/`. They hold public listings only. To re-record one,
run it with `--record-mode=once` (or `rewrite`) from a host that reaches `query1`/`query2`
`finance.yahoo.com`; the `vcr_config` below strips crumbs, cookies and the volatile time window.
The error cassette is the quote cassette with the chart response replaced by a 500 (Yahoo cannot
be asked to fail, and an unknown ticker sends yfinance through Yahoo's consent pages).
"""

import math
import threading
import time
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI, Request
from vcr import errors as vcr_errors  # pyright: ignore[reportMissingTypeStubs]

from app.marketdata.adapters.inbound.http import get_market_data_provider
from app.marketdata.adapters.outbound import yahoo as yahoo_module
from app.marketdata.adapters.outbound.provider_notices import OutboxProviderNotices
from app.marketdata.adapters.outbound.request_budget import SqlRequestBudget
from app.marketdata.adapters.outbound.resilience import Resilience
from app.marketdata.adapters.outbound.yahoo import YahooMarketDataProvider
from app.marketdata.application.errors import (
    ListingMismatchError,
    ProviderError,
    ProviderUnavailableError,
)
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.platform.app_factory import create_production_app
from app.platform.clock import FixedClock
from app.platform.problems import ProblemError
from app.platform.settings import Settings
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from tests.marketdata.fakes import RecordingNotices

CASSETTES = str(Path(__file__).parent / "cassettes")
EUR = Currency("EUR")

# Public funds: the iShares Core S&P 500 (Milan, EUR) and the iShares Core MSCI World (London,
# USD; Xetra, EUR). `ZZTEST000012` is a fake ISIN no provider knows.
SP500_ISIN = ISIN("IE00B5BMR087")
WORLD_ISIN = ISIN("IE00B4L5Y983")
UNKNOWN_ISIN = ISIN("ZZTEST000012")

NOW = datetime(2026, 11, 24, 17, 0, tzinfo=UTC)

# Read off the recorded JSON by hand (its closes are binary floats, e.g. 129.97500610351562). The
# fund distributes nothing and did not split in the window, so its Quoted close (Yahoo's `close`)
# equals its Adjusted close (`adjclose`) on every day.
_RECORDED_CLOSES = [
    (date(2026, 11, 16), "129.9750"),
    (date(2026, 11, 17), "127.0800"),
    (date(2026, 11, 18), "127.1050"),
    (date(2026, 11, 19), "126.7900"),
    (date(2026, 11, 20), "122.7150"),
    (date(2026, 11, 23), "126.6450"),
    (date(2026, 11, 24), "124.5650"),
]
EXPECTED_BARS = [PriceBar(day, Decimal(c), Decimal(c)) for day, c in _RECORDED_CLOSES]
EXPECTED_QUOTE = Quote(
    Money(Decimal("124.5650"), EUR),
    datetime(2026, 11, 24, 16, 35, 55, tzinfo=UTC),
    NOW,
)


def _scrub_response(response: dict[str, Any]) -> dict[str, Any]:
    """Drop cookies; the crumb endpoint's short plain-text body is a session token."""
    headers = response.get("headers", {})
    for name in [h for h in headers if h.lower() in ("set-cookie", "set-cookie2")]:
        del headers[name]
    body = response["body"]["string"]
    text = body.decode() if isinstance(body, bytes) else body
    if text and len(text) < 40 and not text.lstrip().startswith(("{", "<")):
        response["body"]["string"] = b"REDACTEDCRUMB"
    return response


@pytest.fixture(scope="module")
def vcr_cassette_dir() -> str:
    return CASSETTES


@pytest.fixture(scope="module")
def vcr_config() -> dict[str, Any]:
    return {
        "filter_query_parameters": ["crumb", "period1", "period2"],
        "filter_headers": ["cookie", "authorization", "user-agent"],
        "before_record_response": _scrub_response,
        # yfinance asks for its cookie again when the scrubbed jar is empty.
        "allow_playback_repeats": True,
        "match_on": ["method", "scheme", "host", "path", "query"],
    }


class _NoCookieCache:
    """A cookie cache that remembers nothing, so no test inherits another's (or the laptop's)."""

    def lookup(self, _name: str) -> None:
        return None

    def store(self, _name: str, _value: object) -> None:
        return None


@pytest.fixture(autouse=True)
def _yfinance_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """yfinance keeps a timezone and cookie cache on disk; keep it in the test's temp dir."""
    # Not `import yfinance` here: only the adapter module may, and it must import it first.
    yahoo_module.yf.set_tz_cache_location(str(tmp_path))
    # The new location alone is not enough: yfinance's process-wide timezone cache keeps the
    # database of the first test that looked a timezone up, so a later test found that test's
    # timezones and skipped the `range=1d` request its cassette lacked. Such a test failed when
    # run alone or first, e.g. `uv run pytest -p randomly --randomly-seed=523127494
    # tests/marketdata/test_yahoo_provider.py` or the quote test on its own. Dropping the cache
    # makes each test look its timezones up again, from its own cassette.
    tz_caches: Any = yahoo_module.yf.cache._TzCacheManager  # pyright: ignore[reportPrivateUsage]
    monkeypatch.setattr(tz_caches, "_tz_cache", None)
    monkeypatch.setattr(yahoo_module.yf.cache, "get_cookie_cache", lambda: _NoCookieCache())
    # yfinance shares one session (cookie and crumb) process-wide; a cassette must not depend on
    # which test ran first, so every test starts with a cold session.
    singletons: dict[Any, Any] = yahoo_module.yf.data.SingletonMeta._instances  # pyright: ignore[reportPrivateUsage]
    singletons.clear()
    yield
    singletons.clear()


@pytest.fixture(autouse=True)
def _one_request_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """Concurrent lookups interleave yfinance's shared state, so the requests made (and a
    cassette's contents) would vary from run to run."""
    monkeypatch.setattr(yahoo_module, "SEARCH_CONCURRENCY", 1)


def _assert_no_unrecorded_request(misses: list[str]) -> None:
    if misses:
        raise AssertionError("requests missing from the cassette: " + "; ".join(misses))


@pytest.fixture(autouse=True)
def _no_unrecorded_request(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Iterator[None]:
    """Fail a test whose request is missing from its cassette.

    The adapter maps VCR's miss to `ProviderError`, which the ISIN search swallows on purpose,
    so without this a stale cassette would pass silently.
    """
    misses: list[str] = []
    miss: Any = vcr_errors.CannotOverwriteExistingCassetteException
    original: Any = miss.__init__

    def record(self: Any, *args: Any, **kwargs: Any) -> None:
        original(self, *args, **kwargs)
        misses.append(str(kwargs.get("failed_request", "")))

    monkeypatch.setattr(miss, "__init__", record)
    yield
    if request.node.name == "test_an_http_error_from_yahoo_is_a_provider_error":
        return  # the hand-edited 500 cassette: yfinance's follow-up consent request is unrecorded
    _assert_no_unrecorded_request(misses)


class _Naps:
    """Records every backoff sleep: a recorded response must never need a retry."""

    def __init__(self) -> None:
        self.slept: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.slept.append(seconds)


class _Budget:
    async def try_consume(self, day: date) -> bool:
        return True


def _provider(naps: _Naps | None = None) -> YahooMarketDataProvider:
    """A provider whose retries do not wait."""
    clock = FixedClock(NOW)
    resilience = Resilience(
        clock, budget=_Budget(), notices=RecordingNotices(), sleep=naps or _Naps()
    )
    return YahooMarketDataProvider(clock, resilience)


@pytest.fixture
def yahoo() -> Iterator[YahooMarketDataProvider]:
    naps = _Naps()
    yield _provider(naps)
    assert naps.slept == [], "a recorded response triggered a retry"


@pytest.mark.vcr
async def test_search_by_isin_maps_every_field_of_a_eur_listing(
    yahoo: YahooMarketDataProvider,
) -> None:
    found = await yahoo.search(SP500_ISIN.value)

    assert [(x.isin, x.exchange, x.ticker, x.currency) for x in found] == [
        (SP500_ISIN, exchange, ticker, Currency(currency))
        for exchange, ticker, currency in [
            ("XMIL", "CSSPX.MI", "EUR"),
            ("XETR", "SXR8.DE", "EUR"),
            ("XLON", "CSPX.L", "USD"),
            ("XAMS", "CSPX.AS", "EUR"),
            ("XLON", "CSP1.L", "GBP"),
            ("XSWX", "CSSPX.SW", "USD"),
        ]
    ]
    assert {x.name for x in found} == {"iShares Core S&P 500 UCITS ETF USD (Acc)"}


@pytest.mark.vcr
async def test_search_by_isin_returns_the_non_eur_listing_with_its_currency(
    yahoo: YahooMarketDataProvider,
) -> None:
    found = await yahoo.search(WORLD_ISIN.value)

    # The London USD hit first, then the other listings of the same fund found by its name.
    assert [(x.isin, x.exchange, x.ticker, x.currency) for x in found] == [
        (WORLD_ISIN, exchange, ticker, Currency(currency))
        for exchange, ticker, currency in [
            ("XLON", "IWDA.L", "USD"),
            ("XAMS", "IWDA.AS", "EUR"),
            ("XETR", "EUNL.DE", "EUR"),
            ("XMIL", "SWDA.MI", "EUR"),
            ("XLON", "SWDA.L", "GBP"),
            ("XSWX", "SWDA.SW", "USD"),
        ]
    ]


@pytest.mark.vcr
async def test_search_for_an_unknown_isin_is_empty(yahoo: YahooMarketDataProvider) -> None:
    assert await yahoo.search(UNKNOWN_ISIN.value) == []


# Apple's ISIN is public. The ISIN lookup only works for tickers like this one (it is wrong or
# empty for most European listings, which is why `_isin_for` double-checks it).
APPLE_ISIN = ISIN("US0378331005")


@pytest.mark.vcr
async def test_search_by_ticker_maps_every_field_including_the_looked_up_isin(
    yahoo: YahooMarketDataProvider,
) -> None:
    found = await yahoo.search("AAPL")

    apple = next(x for x in found if x.ticker == "AAPL")
    assert (apple.isin, apple.exchange, apple.currency) == (APPLE_ISIN, "NMS", Currency("USD"))
    assert apple.name == "Apple Inc."


@pytest.mark.vcr
async def test_search_by_name_returns_only_listings_that_carry_an_isin(
    yahoo: YahooMarketDataProvider,
) -> None:
    found = await yahoo.search("Apple Inc")

    assert APPLE_ISIN in [x.isin for x in found]
    assert all(x.isin.value for x in found)


class _FakeYf:
    """`yfinance` stand-in: the lookup answers `isin`, Yahoo's ISIN search lists `listed`."""

    def __init__(self, isin: str, listed: list[str]) -> None:
        self._isin = isin
        self._listed = listed

    def Ticker(self, _ticker: str) -> Any:  # noqa: N802
        isin = self._isin

        class _T:
            def get_isin(self) -> str:
                return isin

        return _T()

    def Search(self, *_args: Any, **_kwargs: Any) -> Any:  # noqa: N802
        return type(
            "S", (), {"quotes": [{"symbol": s, "quoteType": "ETF"} for s in self._listed]}
        )()


def test_an_isin_yahoo_does_not_list_under_the_ticker_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(yahoo_module, "yf", _FakeYf("US0378331005", ["OTHER.DE"]))
    assert yahoo_module._isin_for("ENI.MI") is None  # pyright: ignore[reportPrivateUsage]

    monkeypatch.setattr(yahoo_module, "yf", _FakeYf("-", []))
    assert yahoo_module._isin_for("ENI.MI") is None  # pyright: ignore[reportPrivateUsage]

    monkeypatch.setattr(yahoo_module, "yf", _FakeYf("US0378331005", ["ENI.MI"]))
    assert yahoo_module._isin_for("ENI.MI") == APPLE_ISIN  # pyright: ignore[reportPrivateUsage]


def _no_isin(_ticker: str) -> None:
    return None


def _one_candidate(_query: str) -> list[dict[str, Any]]:
    return [{"symbol": "X.DE"}]


async def test_a_result_without_an_isin_is_left_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(yahoo_module, "_isin_for", _no_isin)
    monkeypatch.setattr(yahoo_module, "_search_quotes", _one_candidate)

    assert await _provider().search("anything") == []


async def test_a_failed_isin_lookup_is_a_provider_unavailable_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def lookup_fails(_ticker: str) -> None:
        raise yahoo_module.requests.ConnectionError

    monkeypatch.setattr(yahoo_module, "_isin_for", lookup_fails)
    monkeypatch.setattr(yahoo_module, "_search_quotes", _one_candidate)

    with pytest.raises(ProviderUnavailableError):
        await _provider().search("anything")


async def test_a_non_transient_isin_lookup_failure_drops_only_that_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def lookup(ticker: str) -> ISIN | None:
        if ticker == "BAD.DE":
            raise ValueError("businessinsider answered with an error page")
        return APPLE_ISIN

    def metadata(_ticker: str) -> dict[str, Any]:
        return {"currency": "EUR", "exchangeName": "GER"}

    def candidates(_query: str) -> list[dict[str, Any]]:
        return [{"symbol": "BAD.DE"}, {"symbol": "GOOD.DE"}]

    monkeypatch.setattr(yahoo_module, "_isin_for", lookup)
    monkeypatch.setattr(yahoo_module, "_metadata", metadata)
    monkeypatch.setattr(yahoo_module, "_search_quotes", candidates)

    found = await _provider().search("anything")

    assert [x.ticker for x in found] == ["GOOD.DE"]


def _isin_lookup_says(isin: ISIN | None) -> Callable[[str], ISIN | None]:
    return lambda _ticker: isin


@pytest.mark.vcr
async def test_resolve_maps_the_xetra_listing_with_its_currency(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    monkeypatch.setattr(yahoo_module, "_isin_for", _isin_lookup_says(WORLD_ISIN))
    found = await yahoo.resolve(WORLD_ISIN, "XETR", "EUNL.DE")

    assert (found.isin, found.exchange, found.ticker, found.currency) == (
        WORLD_ISIN,
        "XETR",
        "EUNL.DE",
        EUR,
    )
    assert found.name == "iShares Core MSCI World UCITS ETF USD (Acc)"


def test_the_first_trade_time_of_the_chart_metadata_becomes_the_first_trading_date_hint():
    meta = {"currency": "EUR", "exchangeName": "GER", "firstTradeDate": 1_273_046_400}

    assert yahoo_module._listing(  # pyright: ignore[reportPrivateUsage] - pure mapping
        WORLD_ISIN, "EUNL.DE", meta
    ).first_trading_date == date(2010, 5, 5)


def test_a_missing_first_trade_time_leaves_the_hint_empty():
    meta = {"currency": "EUR", "exchangeName": "GER", "firstTradeDate": None}

    assert (
        yahoo_module._listing(  # pyright: ignore[reportPrivateUsage] - pure mapping
            WORLD_ISIN, "EUNL.DE", meta
        ).first_trading_date
        is None
    )


@pytest.mark.vcr("test_resolve_maps_the_xetra_listing_with_its_currency.yaml")
async def test_resolve_refuses_a_ticker_listed_on_another_exchange(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    monkeypatch.setattr(yahoo_module, "_isin_for", _isin_lookup_says(WORLD_ISIN))
    with pytest.raises(ProviderError):
        await yahoo.resolve(WORLD_ISIN, "XPAR", "EUNL.DE")


@pytest.mark.vcr("test_resolve_maps_the_xetra_listing_with_its_currency.yaml")
async def test_resolve_refuses_a_ticker_listed_under_another_isin(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    monkeypatch.setattr(yahoo_module, "_isin_for", _isin_lookup_says(SP500_ISIN))
    with pytest.raises(ListingMismatchError):
        await yahoo.resolve(WORLD_ISIN, "XETR", "EUNL.DE")


@pytest.mark.vcr("test_resolve_maps_the_xetra_listing_with_its_currency.yaml")
async def test_resolve_trusts_an_isin_the_lookup_cannot_confirm(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    monkeypatch.setattr(yahoo_module, "_isin_for", _isin_lookup_says(None))
    assert (await yahoo.resolve(WORLD_ISIN, "XETR", "EUNL.DE")).isin == WORLD_ISIN


@pytest.mark.parametrize(
    ("quoted", "currency", "price"),
    [
        ("GBp", "GBP", Decimal("1.2345")),
        ("ZAc", "ZAR", Decimal("1.2345")),
        ("USD", "USD", Decimal("123.4500")),
    ],
)
async def test_pence_and_cents_listings_map_to_the_major_currency(
    monkeypatch: pytest.MonkeyPatch,
    yahoo: YahooMarketDataProvider,
    quoted: str,
    currency: str,
    price: Decimal,
) -> None:
    meta = {
        "currency": quoted,
        "exchangeName": "LSE",
        "regularMarketPrice": 123.45,
        "regularMarketTime": 1_795_000_000,
    }

    def chart(_ticker: str, **_kw: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        return {}, meta

    monkeypatch.setattr(yahoo_module, "_chart", chart)
    monkeypatch.setattr(yahoo_module, "_isin_for", _isin_lookup_says(WORLD_ISIN))

    listing = await yahoo.resolve(WORLD_ISIN, "XLON", "IWDA.L")
    quote = await yahoo.quote("IWDA.L")

    assert listing.currency == Currency(currency)
    assert (quote.price.currency, quote.price.amount) == (Currency(currency), price)


async def test_a_search_returns_up_to_twenty_listings(monkeypatch: pytest.MonkeyPatch) -> None:
    candidates = [{"symbol": f"T{n}.DE"} for n in range(25)]

    def search(_query: str) -> list[dict[str, Any]]:
        return candidates

    def metadata(_ticker: str) -> dict[str, Any]:
        return {"currency": "EUR", "exchangeName": "GER"}

    monkeypatch.setattr(yahoo_module, "_search_quotes", search)
    monkeypatch.setattr(yahoo_module, "_isin_for", _isin_lookup_says(APPLE_ISIN))
    monkeypatch.setattr(yahoo_module, "_metadata", metadata)

    assert len(await _provider().search("anything")) == 20


@pytest.mark.vcr
async def test_daily_history_maps_dates_and_adjusted_closes_to_four_places(
    yahoo: YahooMarketDataProvider,
) -> None:
    bars = await yahoo.daily_history("EUNL.DE", date(2026, 11, 16))

    assert bars == EXPECTED_BARS
    assert all(b.adjusted_close == b.adjusted_close.quantize(Decimal("0.0001")) for b in bars)


def _day(d: int) -> datetime:
    return datetime(2026, 3, d, tzinfo=UTC)


async def test_daily_history_reads_the_quoted_close_beside_the_adjusted_close(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    # A pence listing that paid a distribution and split 1:10 on 4 March. Yahoo's `close` is
    # already divided by the split; the Quoted close is what the exchange showed that day.
    frame = {
        "Close": {_day(2): 250.0, _day(3): 260.0, _day(4): 26.5, _day(5): math.nan},
        "Adj Close": {_day(2): 240.0, _day(3): 250.0, _day(4): 26.0, _day(5): 27.0},
        "Stock Splits": {_day(2): 0.0, _day(3): 0.0, _day(4): 10.0, _day(5): 0.0},
    }

    def chart(_ticker: str, **_kw: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        return frame, {"currency": "GBp"}

    monkeypatch.setattr(yahoo_module, "_chart", chart)

    bars = await yahoo.daily_history("X.L", date(2026, 3, 2))

    assert bars == [
        PriceBar(date(2026, 3, 2), Decimal("2.4000"), Decimal("25.0000")),
        PriceBar(date(2026, 3, 3), Decimal("2.5000"), Decimal("26.0000")),
        PriceBar(date(2026, 3, 4), Decimal("0.2600"), Decimal("0.2650")),
        PriceBar(date(2026, 3, 5), Decimal("0.2700"), None),
    ]


async def test_a_start_after_today_has_no_bars_and_is_not_an_error(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    # The case "last stored day + 1" meets on a day without a new bar. Yahoo answers it with an
    # "Invalid input - start date cannot be after end date" error (yfinance does not raise it
    # client-side); the chart call is faked here so the test never reaches the network.
    def start_after_end(_ticker: str, **_kw: Any) -> None:
        raise yahoo_module.yf.exceptions.YFPricesMissingError(
            "EUNL.DE", "range", "Invalid input - start date cannot be after end date."
        )

    monkeypatch.setattr(yahoo_module, "_chart", start_after_end)

    assert await yahoo.daily_history("EUNL.DE", date(2099, 1, 4)) == []


async def test_a_missing_payload_is_a_provider_error(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    def no_payload(_ticker: str, **_kw: Any) -> None:
        raise yahoo_module.yf.exceptions.YFPricesMissingError("X.DE", None)

    monkeypatch.setattr(yahoo_module, "_chart", no_payload)

    with pytest.raises(ProviderError):
        await yahoo.daily_history("X.DE", date(2026, 11, 21))


@pytest.mark.parametrize("reason", [None, "Data doesn't exist for startDate = 1, endDate = 2"])
async def test_a_chart_without_bars_is_an_empty_history(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider, reason: str | None
) -> None:
    def no_bars(_ticker: str, **_kw: Any) -> None:
        raise yahoo_module.yf.exceptions.YFPricesMissingError("X.DE", "range", reason)

    monkeypatch.setattr(yahoo_module, "_chart", no_bars)

    assert await yahoo.daily_history("X.DE", date(2026, 11, 21)) == []


async def test_a_delisted_ticker_is_still_a_provider_error(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    def delisted(_ticker: str, **_kw: Any) -> None:
        raise yahoo_module.yf.exceptions.YFPricesMissingError(
            "X.DE", "range", "No data found, symbol may be delisted"
        )

    monkeypatch.setattr(yahoo_module, "_chart", delisted)

    with pytest.raises(ProviderError):
        await yahoo.daily_history("X.DE", date(2026, 11, 21))


async def test_a_reason_less_missing_prices_error_with_a_status_code_is_a_provider_error(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    def rate_limited_body(_ticker: str, **_kw: Any) -> None:
        raise yahoo_module.yf.exceptions.YFPricesMissingError(
            "X.DE", "range(Yahoo status_code = 500)"
        )

    monkeypatch.setattr(yahoo_module, "_chart", rate_limited_body)

    with pytest.raises(ProviderError):
        await yahoo.daily_history("X.DE", date(2026, 11, 21))


async def test_a_history_frame_of_an_unexpected_shape_is_a_provider_error(
    monkeypatch: pytest.MonkeyPatch, yahoo: YahooMarketDataProvider
) -> None:
    def no_close_column(_ticker: str, **_kw: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        return {"Open": {}}, {}

    monkeypatch.setattr(yahoo_module, "_chart", no_close_column)

    with pytest.raises(ProviderError):
        await yahoo.daily_history("X.DE", date(2026, 11, 21))


async def test_a_transient_failure_is_retried_and_the_second_attempt_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts: list[int] = []

    def metadata(_ticker: str) -> dict[str, Any]:
        attempts.append(1)
        if len(attempts) == 1:
            raise yahoo_module.requests.ConnectionError
        return {"currency": "EUR", "exchangeName": "GER", "longName": "Fund"}

    monkeypatch.setattr(yahoo_module, "_metadata", metadata)

    listing = await _provider().resolve(SP500_ISIN, "XETR", "EUNL.DE")

    assert listing.ticker == "EUNL.DE" and len(attempts) == 2


async def test_a_slow_isin_lookup_drops_only_its_result(monkeypatch: pytest.MonkeyPatch) -> None:
    def lookup(ticker: str) -> ISIN | None:
        if ticker == "SLOW.DE":
            raise yahoo_module.requests.Timeout
        return APPLE_ISIN

    def metadata(_ticker: str) -> dict[str, Any]:
        return {"currency": "EUR", "exchangeName": "GER"}

    def candidates(_query: str) -> list[dict[str, Any]]:
        return [{"symbol": "SLOW.DE"}, {"symbol": "GOOD.DE"}]

    monkeypatch.setattr(yahoo_module, "_isin_for", lookup)
    monkeypatch.setattr(yahoo_module, "_metadata", metadata)
    monkeypatch.setattr(yahoo_module, "_search_quotes", candidates)

    found = await _provider().search("anything")

    assert [x.ticker for x in found] == ["GOOD.DE"]


async def test_a_search_where_every_lookup_is_unavailable_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def lookup(_ticker: str) -> ISIN | None:
        raise yahoo_module.requests.Timeout

    def candidates(_query: str) -> list[dict[str, Any]]:
        return [{"symbol": "A.DE"}, {"symbol": "B.DE"}]

    monkeypatch.setattr(yahoo_module, "_isin_for", lookup)
    monkeypatch.setattr(yahoo_module, "_search_quotes", candidates)

    with pytest.raises(ProviderUnavailableError):
        await _provider().search("anything")


@pytest.mark.vcr
async def test_quote_maps_price_and_as_of(yahoo: YahooMarketDataProvider) -> None:
    found = await yahoo.quote("EUNL.DE")

    assert found == EXPECTED_QUOTE


@pytest.mark.vcr
async def test_an_http_error_from_yahoo_is_a_provider_error(yahoo: YahooMarketDataProvider) -> None:
    with pytest.raises(ProviderError) as raised:
        await yahoo.quote("EUNL.DE")
    assert type(raised.value) is ProviderError  # not the unavailable subclass


async def test_a_rate_limited_call_is_a_provider_unavailable_error() -> None:
    def rate_limited() -> None:
        raise yahoo_module.yf.exceptions.YFRateLimitError

    with pytest.raises(ProviderUnavailableError):
        await yahoo_module._call(rate_limited)  # pyright: ignore[reportPrivateUsage]


async def test_a_connection_failure_hidden_by_the_cookie_fetch_bug_is_unavailable() -> None:
    def cookie_fetch() -> None:
        try:
            raise yahoo_module.requests.ConnectionError
        except yahoo_module.requests.exceptions.DNSError:  # type: ignore[attr-defined]  # absent in requests
            pass

    with pytest.raises(ProviderUnavailableError):
        await yahoo_module._call(cookie_fetch)  # pyright: ignore[reportPrivateUsage]


async def test_a_call_over_the_timeout_is_a_provider_unavailable_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(yahoo_module, "CALL_TIMEOUT_SECONDS", 0.05)

    with pytest.raises(ProviderUnavailableError):
        await yahoo_module._call(lambda: time.sleep(0.5))  # pyright: ignore[reportPrivateUsage]


def test_the_production_app_wires_yahoo_as_the_provider() -> None:
    app = create_production_app(
        Settings(db_password="test", market_data_provider="yahoo")  # pyright: ignore[reportCallIssue]
    )
    request = Request({"type": "http", "app": app, "headers": []})
    assert isinstance(get_market_data_provider(request), YahooMarketDataProvider)


def test_the_production_app_wires_outbox_notices_into_the_resilience() -> None:
    app = create_production_app(
        Settings(db_password="test", market_data_provider="yahoo")  # pyright: ignore[reportCallIssue]
    )
    request = Request({"type": "http", "app": app, "headers": []})
    provider = get_market_data_provider(request)
    assert isinstance(provider, YahooMarketDataProvider)
    resilience = provider._resilience  # pyright: ignore[reportPrivateUsage]
    assert isinstance(resilience._notices, OutboxProviderNotices)  # pyright: ignore[reportPrivateUsage]
    assert isinstance(resilience._budget, SqlRequestBudget)  # pyright: ignore[reportPrivateUsage]


async def test_an_app_built_without_a_provider_answers_503(migrated_app: FastAPI) -> None:
    request = Request({"type": "http", "app": migrated_app, "headers": []})
    with pytest.raises(ProblemError) as raised:
        get_market_data_provider(request)
    assert raised.value.status == 503


FUND_NAME = "Invesco S&P 500 High Dividend Low Volatility UCITS ETF Dist"


def _fund_provider(
    monkeypatch: pytest.MonkeyPatch,
    *,
    by_name: list[str] | Exception,
    names: dict[str, str],
    searches: list[str],
) -> YahooMarketDataProvider:
    """Yahoo as seen for the ISIN of a fund listed in London (USD), found by ISIN as HDLV.L."""
    currencies = {"HDLV.L": "USD", "HDLV.DE": "EUR", "HDLV.AS": "EUR", "OTHER.DE": "EUR"}
    exchanges = {"HDLV.L": "LSE", "HDLV.DE": "GER", "HDLV.AS": "AMS", "OTHER.DE": "GER"}

    def search(query: str) -> list[dict[str, Any]]:
        searches.append(query)
        if query == "IE00BWTN6Y99":
            return [{"symbol": "HDLV.L"}]
        if isinstance(by_name, Exception):
            raise by_name
        return [{"symbol": s} for s in by_name]

    def metadata(ticker: str) -> dict[str, Any]:
        return {
            "currency": currencies[ticker],
            "exchangeName": exchanges[ticker],
            "longName": names[ticker],
        }

    monkeypatch.setattr(yahoo_module, "_search_quotes", search)
    monkeypatch.setattr(yahoo_module, "_metadata", metadata)
    return _provider()


async def test_an_isin_search_also_returns_the_listings_found_by_the_funds_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    searches: list[str] = []
    names = {
        "HDLV.L": FUND_NAME,
        "HDLV.DE": f"  {FUND_NAME.upper()} ",  # case and whitespace do not matter
        "HDLV.AS": FUND_NAME,
    }
    provider = _fund_provider(
        monkeypatch, by_name=["HDLV.L", "HDLV.DE", "HDLV.AS"], names=names, searches=searches
    )

    found = await provider.search("IE00BWTN6Y99")

    assert [(x.ticker, x.exchange, x.currency.code, x.isin.value) for x in found] == [
        ("HDLV.L", "XLON", "USD", "IE00BWTN6Y99"),
        ("HDLV.DE", "XETR", "EUR", "IE00BWTN6Y99"),
        ("HDLV.AS", "XAMS", "EUR", "IE00BWTN6Y99"),
    ]
    assert searches == ["IE00BWTN6Y99", FUND_NAME]  # one extra search, no duplicates


async def test_a_listing_of_another_share_class_is_left_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    names = {
        "HDLV.L": FUND_NAME,
        "HDLV.DE": FUND_NAME,
        "OTHER.DE": FUND_NAME.replace("Dist", "Acc"),
    }
    provider = _fund_provider(
        monkeypatch, by_name=["HDLV.DE", "OTHER.DE"], names=names, searches=[]
    )

    found = await provider.search("IE00BWTN6Y99")

    assert [x.ticker for x in found] == ["HDLV.L", "HDLV.DE"]


@pytest.mark.parametrize(
    "failure",
    [ProviderError("no"), ProviderUnavailableError("down")],
)
async def test_a_failing_name_search_still_returns_the_isin_hit(
    monkeypatch: pytest.MonkeyPatch, failure: Exception
) -> None:
    provider = _fund_provider(
        monkeypatch, by_name=failure, names={"HDLV.L": FUND_NAME}, searches=[]
    )

    found = await provider.search("IE00BWTN6Y99")

    assert [x.ticker for x in found] == ["HDLV.L"]


async def test_an_isin_search_without_a_hit_does_not_search_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    searches: list[str] = []

    def search(query: str) -> list[dict[str, Any]]:
        searches.append(query)
        return []

    monkeypatch.setattr(yahoo_module, "_search_quotes", search)

    assert await _provider().search("IE00BWTN6Y99") == []
    assert searches == ["IE00BWTN6Y99"]


async def test_the_name_rule_needs_a_long_name_on_both_sides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A short name is often truncated and can drop the share class: never match on it."""
    searches: list[str] = []
    provider = _fund_provider(
        monkeypatch,
        by_name=["HDLV.DE"],
        names={"HDLV.L": FUND_NAME, "HDLV.DE": FUND_NAME},
        searches=searches,
    )
    original = yahoo_module._metadata  # pyright: ignore[reportPrivateUsage]

    def short_only(ticker: str) -> dict[str, Any]:
        meta = original(ticker)
        if ticker == "HDLV.DE":
            meta["shortName"] = meta.pop("longName")
        return meta

    monkeypatch.setattr(yahoo_module, "_metadata", short_only)

    found = await provider.search("IE00BWTN6Y99")

    assert [x.ticker for x in found] == ["HDLV.L"]


@pytest.mark.parametrize("currency", [None, "???"])
async def test_a_same_name_candidate_without_a_usable_currency_is_skipped(
    monkeypatch: pytest.MonkeyPatch, currency: str | None
) -> None:
    provider = _fund_provider(
        monkeypatch,
        by_name=["HDLV.DE", "HDLV.AS"],
        names={"HDLV.L": FUND_NAME, "HDLV.DE": FUND_NAME, "HDLV.AS": FUND_NAME},
        searches=[],
    )
    original = yahoo_module._metadata  # pyright: ignore[reportPrivateUsage]

    def broken(ticker: str) -> dict[str, Any]:
        meta = original(ticker)
        if ticker == "HDLV.DE":
            meta["currency"] = currency
        return meta

    monkeypatch.setattr(yahoo_module, "_metadata", broken)

    found = await provider.search("IE00BWTN6Y99")

    assert [x.ticker for x in found] == ["HDLV.L", "HDLV.AS"]


async def test_name_search_metadata_lookups_stop_at_the_result_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tickers = [f"T{i}.DE" for i in range(30)]
    names = {"HDLV.L": FUND_NAME, **{t: FUND_NAME for t in tickers}}
    currencies = dict.fromkeys(tickers, "EUR")
    provider = _fund_provider(monkeypatch, by_name=tickers, names=names, searches=[])
    looked_up: list[str] = []
    original = yahoo_module._metadata  # pyright: ignore[reportPrivateUsage]

    def counting(ticker: str) -> dict[str, Any]:
        looked_up.append(ticker)
        if ticker in currencies:
            return {"currency": "EUR", "exchangeName": "GER", "longName": FUND_NAME}
        return original(ticker)

    monkeypatch.setattr(yahoo_module, "_metadata", counting)

    found = await provider.search("IE00BWTN6Y99")

    assert len(found) == yahoo_module.MAX_SEARCH_RESULTS
    assert len(looked_up) == yahoo_module.MAX_SEARCH_RESULTS  # the ISIN hit plus 19 candidates


async def test_a_name_search_candidate_whose_metadata_is_unavailable_is_skipped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One candidate being unreachable never fails the ISIN search or hides the others."""
    provider = _fund_provider(
        monkeypatch,
        by_name=["HDLV.DE", "HDLV.AS"],
        names={"HDLV.L": FUND_NAME, "HDLV.DE": FUND_NAME, "HDLV.AS": FUND_NAME},
        searches=[],
    )
    original = yahoo_module._metadata  # pyright: ignore[reportPrivateUsage]

    def down(ticker: str) -> dict[str, Any]:
        if ticker == "HDLV.DE":
            raise ProviderUnavailableError("down")
        return original(ticker)

    monkeypatch.setattr(yahoo_module, "_metadata", down)

    found = await provider.search("IE00BWTN6Y99")

    assert [x.ticker for x in found] == ["HDLV.L", "HDLV.AS"]


async def test_lookups_run_concurrently_up_to_the_search_concurrency(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other tests pin the concurrency to 1 for stable cassettes; here it is the real 4."""
    monkeypatch.setattr(yahoo_module, "SEARCH_CONCURRENCY", 4)
    tickers = [f"T{i}.DE" for i in range(8)]
    lock = threading.Lock()
    running = 0
    most = 0

    def search(_query: str) -> list[dict[str, Any]]:
        return [{"symbol": t} for t in tickers]

    def metadata(_ticker: str) -> dict[str, Any]:
        nonlocal running, most
        with lock:
            running += 1
            most = max(most, running)
        time.sleep(0.05)
        with lock:
            running -= 1
        return {"currency": "EUR", "exchangeName": "GER", "longName": FUND_NAME}

    monkeypatch.setattr(yahoo_module, "_search_quotes", search)
    monkeypatch.setattr(yahoo_module, "_isin_for", _isin_lookup_says(WORLD_ISIN))
    monkeypatch.setattr(yahoo_module, "_metadata", metadata)

    found = await _provider().search("some fund")

    assert [x.ticker for x in found] == tickers  # concurrent, yet in result order
    assert most == 4


def _same_name_provider(
    monkeypatch: pytest.MonkeyPatch, names: dict[str, str | None]
) -> YahooMarketDataProvider:
    """A ticker query for a listing Yahoo's ISIN search does not list under its ISIN; the ISIN
    search lists the fund's London ticker (HDLV.L) instead."""

    def search(_query: str) -> list[dict[str, Any]]:
        return [{"symbol": "HDLV.DE"}]

    def metadata(ticker: str) -> dict[str, Any]:
        meta: dict[str, Any] = {"currency": "EUR", "exchangeName": "GER"}
        if names[ticker]:
            meta["longName"] = names[ticker]
        return meta

    def lookup(_ticker: str) -> tuple[ISIN, list[str]]:
        return WORLD_ISIN, ["HDLV.L"]

    monkeypatch.setattr(yahoo_module, "_search_quotes", search)
    monkeypatch.setattr(yahoo_module, "_isin_for", _no_isin)
    monkeypatch.setattr(yahoo_module, "_isin_listing", lookup)
    monkeypatch.setattr(yahoo_module, "_metadata", metadata)
    return _provider()


async def test_a_ticker_query_keeps_a_listing_with_the_same_name_as_the_isins_listing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = _same_name_provider(
        monkeypatch, {"HDLV.L": FUND_NAME, "HDLV.DE": f" {FUND_NAME.upper()} "}
    )

    found = await provider.search("HDLV.DE")

    assert [(x.ticker, x.isin) for x in found] == [("HDLV.DE", WORLD_ISIN)]


@pytest.mark.parametrize(
    "names",
    [
        {"HDLV.L": FUND_NAME, "HDLV.DE": FUND_NAME.replace("Dist", "Acc")},  # another share class
        {"HDLV.L": FUND_NAME, "HDLV.DE": None},  # no long name on the ticker
        {"HDLV.L": None, "HDLV.DE": None},  # no long name on either side
    ],
)
async def test_a_ticker_query_drops_a_listing_the_same_name_rule_does_not_confirm(
    monkeypatch: pytest.MonkeyPatch, names: dict[str, str | None]
) -> None:
    assert await _same_name_provider(monkeypatch, names).search("HDLV.DE") == []


def test_the_isin_listing_of_a_ticker_is_the_lookup_and_the_tickers_listed_under_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(yahoo_module, "yf", _FakeYf("US0378331005", ["A.L", "A.DE"]))
    assert yahoo_module._isin_listing("A.DE") == (  # pyright: ignore[reportPrivateUsage]
        APPLE_ISIN,
        ["A.L", "A.DE"],
    )

    monkeypatch.setattr(yahoo_module, "yf", _FakeYf("-", ["A.L"]))
    assert yahoo_module._isin_listing("A.DE") is None  # pyright: ignore[reportPrivateUsage]


def test_a_missing_cassette_request_is_named_in_the_failure() -> None:
    with pytest.raises(AssertionError, match=r"\(GET\) https://query1\.finance\.yahoo\.com/x"):
        _assert_no_unrecorded_request(["<Request (GET) https://query1.finance.yahoo.com/x>"])

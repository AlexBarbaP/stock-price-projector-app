"""Probe how well Yahoo covers a list of ISINs (spec 03, ticket 04).

    cd backend && uv run python -m tools.probe_isins [--file backend/tools/probe/isins.local.txt]

An owner tool, never imported by `src/app`. It reads ISINs (one per line, `#` comments allowed)
from the git-ignored `tools/probe/isins.local.txt`; the committed tool holds no ISIN list. For each
ISIN it runs `search`, then `daily_history` and `quote` for every listing found, through
`YahooMarketDataProvider`, and prints a coverage table. The provider's `Resilience` gets an
in-memory budget (which also counts the round trips) and a no-op notices adapter. It logs and
prints no prices, quantities or amounts: only dates, currencies, tickers and yes/no.
"""

import argparse
import asyncio
import itertools
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Protocol

from app.marketdata.application.errors import ProviderError, UnavailableReason
from app.marketdata.domain.listing import Listing
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.shared_kernel.isin import ISIN

DEFAULT_FILE = Path(__file__).parent / "probe" / "isins.local.txt"
HISTORY_FROM = date(1990, 1, 1)
GAP_DAYS = 5  # a longer stretch between two bars than a weekend plus a holiday is a gap


class Provider(Protocol):
    async def search(self, query: str) -> list[Listing]: ...
    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]: ...
    async def quote(self, ticker: str) -> Quote: ...


class CountingBudget:
    """In-memory `RequestBudget` that only counts provider round trips."""

    def __init__(self) -> None:
        self.calls = 0

    async def try_consume(self, day: date) -> bool:
        self.calls += 1
        return True


class NoNotices:
    async def unavailable(self, reason: UnavailableReason, until: datetime | None) -> None:
        return None


@dataclass(frozen=True, slots=True)
class ListingCoverage:
    exchange: str
    ticker: str
    currency: str
    first_day: date | None
    last_day: date | None
    bars: int
    gaps: int
    has_quote: bool
    error: str | None = None


@dataclass(slots=True)
class IsinCoverage:
    isin: str
    found: bool = False
    listings: list[ListingCoverage] = field(default_factory=list[ListingCoverage])
    calls: int = 0
    error: str | None = None


def read_isins(path: Path) -> list[ISIN]:
    isins: list[ISIN] = []
    for line in path.read_text().splitlines():
        text = line.split("#", 1)[0].strip()
        if text:
            isins.append(ISIN(text.upper()))
    return isins


def count_gaps(bars: Sequence[PriceBar]) -> int:
    days = sorted(b.day for b in bars)
    return sum(1 for a, b in itertools.pairwise(days) if (b - a).days > GAP_DAYS)


async def _listing_coverage(provider: Provider, listing: Listing) -> ListingCoverage:
    first = last = None
    bars: list[PriceBar] = []
    error: str | None = None
    try:
        bars = await provider.daily_history(listing.ticker, HISTORY_FROM)
    except ProviderError as e:
        error = f"history: {type(e).__name__}"
    if bars:
        first, last = min(b.day for b in bars), max(b.day for b in bars)
    try:
        await provider.quote(listing.ticker)
        has_quote = True
    except ProviderError:
        has_quote = False
    return ListingCoverage(
        listing.exchange,
        listing.ticker,
        listing.currency.code,
        first,
        last,
        len(bars),
        count_gaps(bars),
        has_quote,
        error,
    )


async def probe(
    provider: Provider, budget: CountingBudget, isins: Sequence[ISIN]
) -> list[IsinCoverage]:
    rows: list[IsinCoverage] = []
    for isin in isins:
        before = budget.calls
        row = IsinCoverage(isin.value)
        try:
            listings = await provider.search(isin.value)
            row.found = bool(listings)
            for listing in listings:
                row.listings.append(await _listing_coverage(provider, listing))
        except ProviderError as e:
            row.error = type(e).__name__
        row.calls = budget.calls - before
        rows.append(row)
    return rows


def _yn(value: bool) -> str:
    return "yes" if value else "no"


def format_table(rows: Sequence[IsinCoverage]) -> str:
    header = (
        "ISIN",
        "found",
        "exchange",
        "ticker",
        "ccy",
        "first day",
        "last day",
        "bars",
        "gaps",
        "quote",
        "calls",
    )
    body: list[tuple[str, ...]] = []
    for r in rows:
        if not r.listings:
            body.append(
                (r.isin, _yn(r.found), "-", "-", "-", "-", "-", "-", "-", "-", str(r.calls))
            )
        for i, x in enumerate(r.listings):
            body.append(
                (
                    r.isin if i == 0 else "",
                    _yn(r.found) if i == 0 else "",
                    x.exchange,
                    x.ticker,
                    x.currency,
                    x.first_day.isoformat() if x.first_day else "-",
                    x.last_day.isoformat() if x.last_day else "-",
                    str(x.bars),
                    str(x.gaps),
                    _yn(x.has_quote),
                    str(r.calls) if i == 0 else "",
                )
            )
    table = [header, *body]
    widths = [max(len(row[c]) for row in table) for c in range(len(header))]
    lines = ["  ".join(cell.ljust(w) for cell, w in zip(row, widths, strict=True)) for row in table]
    errors = [f"{r.isin}: {r.error}" for r in rows if r.error]
    errors += [f"{x.ticker}: {x.error}" for r in rows for x in r.listings if x.error]
    total = sum(r.calls for r in rows)
    return "\n".join([*lines, "", f"provider calls: {total}", *errors])


async def _run(path: Path) -> str:
    # Imported here: yfinance and the network stay out of the unit tests.
    from app.marketdata.adapters.outbound.resilience import Resilience
    from app.marketdata.adapters.outbound.yahoo import YahooMarketDataProvider
    from app.platform.clock import SystemClock

    clock = SystemClock()
    budget = CountingBudget()
    resilience = Resilience(clock, budget=budget, notices=NoNotices())
    provider = YahooMarketDataProvider(clock, resilience)
    return format_table(await probe(provider, budget, read_isins(path)))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    args = parser.parse_args(argv)
    if not args.file.exists():
        print(f"No ISIN file at {args.file}", file=sys.stderr)
        return 2
    print(asyncio.run(_run(args.file)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

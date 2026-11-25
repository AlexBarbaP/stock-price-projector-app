"""The ISIN probe: coverage table from a provider, with no network."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from app.marketdata.application.errors import ProviderError
from app.marketdata.domain.listing import Listing
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from tools.probe_isins import CountingBudget, format_table, probe, read_isins

_FOUND = ISIN("ZZTEST000004")
_MISSING = ISIN("ZZTEST000012")


class _Provider:
    async def search(self, query: str) -> list[Listing]:
        if query != _FOUND.value:
            return []
        return [
            Listing(_FOUND, "XETR", "FAKE.DE", "Fake", Currency("EUR")),
            Listing(_FOUND, "XAMS", "FAKE.AS", "Fake", Currency("USD")),
        ]

    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
        if ticker == "FAKE.AS":
            return []
        days = [date(2020, 1, 2), date(2020, 1, 3), date(2020, 2, 3)]  # one 31-day gap
        return [PriceBar(d, Decimal("1.0000")) for d in days]

    async def quote(self, ticker: str) -> Quote:
        raise ProviderError("no quote")


async def test_probe_reports_coverage() -> None:
    budget = CountingBudget()
    rows = await probe(_Provider(), budget, [_FOUND, _MISSING])

    found, missing = rows
    assert found.found
    assert [(x.ticker, x.currency) for x in found.listings] == [
        ("FAKE.DE", "EUR"),
        ("FAKE.AS", "USD"),
    ]
    assert found.listings[0].first_day == date(2020, 1, 2)
    assert found.listings[0].gaps == 1
    assert found.listings[0].has_quote is False
    assert found.listings[1].first_day is None
    assert not missing.found
    assert missing.listings == []

    table = format_table(rows)
    assert "ZZTEST000004" in table
    assert "FAKE.DE" in table
    assert "2020-01-02" in table


def test_read_isins_skips_blanks_and_comments(tmp_path: Path) -> None:
    f = tmp_path / "isins.txt"
    f.write_text("# note\nZZTEST000004\n\n  zztest000012 \n")
    assert [i.value for i in read_isins(f)] == ["ZZTEST000004", "ZZTEST000012"]

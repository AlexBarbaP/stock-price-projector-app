"""The Baseline comparison through the HTTP API (spec 11, seam 3): real Postgres for the session,
fake `PortfolioApi` and `MarketdataApi`, a fixed clock. Expected values are Grill Decision 12's
hand-worked example."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.marketdata.application.api import PricePoint, PriceSeries, SymbolSummary
from app.marketdata.domain.symbol import BackfillState
from app.platform.clock import FixedClock
from app.portfolio.application.api import CashFlow, TransactionType
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.withdrawal.fakes import A, B, FakePortfolio, symbol

BASELINE = "/api/v1/withdrawal/baseline"
EUR = Currency("EUR")


def sell(day: date, symbol_id: SymbolId, quantity: str, price: str) -> CashFlow:
    gross = Decimal(quantity) * Decimal(price)
    return CashFlow(
        transaction_id=uuid4(),
        trade_date=day,
        type=TransactionType.SELL,
        symbol_id=symbol_id,
        quantity=Decimal(quantity),
        price=Decimal(price),
        gross_amount=gross,
        fees=Decimal(1),
        net_amount=gross - 1,
    )


@dataclass
class FakeMarketdata:
    """Quoted closes by symbol: (day, close) points; counts the batch calls. `adjusted` holds
    the adjusted closes, which the Baseline must never read."""

    closes: dict[SymbolId, list[tuple[date, str]]] = field(
        default_factory=dict[SymbolId, list[tuple[date, str]]]
    )
    calls: list[tuple[tuple[SymbolId, ...], DateRange]] = field(
        default_factory=list[tuple[tuple[SymbolId, ...], DateRange]]
    )
    adjusted: dict[SymbolId, list[tuple[date, str]]] = field(
        default_factory=dict[SymbolId, list[tuple[date, str]]]
    )
    currency: Currency = EUR

    async def adjusted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        return {
            s: PriceSeries(
                s,
                self.currency,
                [
                    PricePoint(d, Decimal(c))
                    for d, c in sorted(self.adjusted.get(s, []))
                    if period.contains(d)
                ],
            )
            for s in symbol_ids
        }

    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        return {
            s: SymbolSummary(
                s,
                ISIN("IE00B4L5Y983"),
                "AMS",
                "IWDA",
                "World ETF",
                self.currency,
                BackfillState.COMPLETE,
            )
            for s in symbol_ids
        }

    async def quoted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        self.calls.append((tuple(symbol_ids), period))
        return {
            s: PriceSeries(
                s,
                self.currency,
                [
                    PricePoint(d, Decimal(c))
                    for d, c in sorted(self.closes.get(s, []))
                    if period.contains(d)
                ],
            )
            for s in symbol_ids
        }


@pytest.fixture
def portfolio(migrated_app: FastAPI) -> FakePortfolio:
    fake = FakePortfolio()
    migrated_app.state.portfolio_api = fake
    return fake


@pytest.fixture
def marketdata(migrated_app: FastAPI) -> FakeMarketdata:
    fake = FakeMarketdata()
    migrated_app.state.marketdata_api = fake
    return fake


def today_is(app: FastAPI, day: date) -> None:
    app.state.clock = FixedClock(datetime(day.year, day.month, day.day, 12, tzinfo=UTC))


def month_closes(year: int, closes: Sequence[str]) -> list[tuple[date, str]]:
    """Each month's first trading day (the 2nd, a day after the 1st) and the next day."""
    points: list[tuple[date, str]] = []
    for month, close in enumerate(closes, start=1):
        points += [(date(year, month, 2), close), (date(year, month, 3), "999.0000")]
    return points


def buy(day: date, symbol_id: SymbolId, amount: int) -> CashFlow:
    return CashFlow(
        transaction_id=uuid4(),
        trade_date=day,
        type=TransactionType.BUY,
        symbol_id=symbol_id,
        quantity=Decimal(1),
        price=Decimal(amount),
        gross_amount=Decimal(amount),
        fees=Decimal(0),
        net_amount=Decimal(-amount),
    )


def by_symbol(item: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(s["symbol_id"]): s for s in item["symbols"]}


async def test_grill_decision_12_example_through_the_api(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [
        sell(date(2025, 10, 10), A, "10", "105"),
        sell(date(2025, 11, 4), A, "6", "175"),
        sell(date(2025, 12, 2), A, "8", "112.50"),
        sell(date(2025, 11, 5), B, "12", "100"),
    ]
    marketdata.closes = {
        A: [(date(2025, 10, 1), "100"), (date(2025, 11, 3), "200"), (date(2025, 12, 1), "100")],
        B: [(date(2025, 10, 1), "100"), (date(2025, 11, 3), "100"), (date(2025, 12, 1), "50")],
    }

    r = await logged_in_client.get(BASELINE)

    assert r.status_code == 200
    body = r.json()
    assert body["next_cursor"] is None
    [item] = body["items"]
    assert (item["year"], item["first_month"], item["last_month"]) == (2025, 10, 12)
    symbols = by_symbol(item)
    a, b = symbols[str(A.value)], symbols[str(B.value)]
    assert (a["status"], a["shares_sold"]) == ("compared", "24.000000")
    assert Decimal(str(a["actual_average_price"])) == Decimal("125.0000")
    assert Decimal(str(a["actual_proceeds"])) == Decimal("3000.00")
    assert Decimal(str(a["baseline_average_price"])) == Decimal("120.0000")
    assert Decimal(str(a["baseline_proceeds"])) == Decimal("2880.00")
    assert Decimal(str(a["difference"])) == Decimal("120.00")
    assert Decimal(str(a["difference_percent"])) == Decimal("4.17")
    assert Decimal(str(b["actual_average_price"])) == Decimal("100.0000")
    assert Decimal(str(b["baseline_average_price"])) == Decimal("75.0000")
    assert Decimal(str(b["baseline_proceeds"])) == Decimal("900.00")
    assert Decimal(str(b["difference"])) == Decimal("300.00")
    assert Decimal(str(b["difference_percent"])) == Decimal("33.33")
    assert [m["month"] for m in a["baseline_months"]] == [10, 11, 12]
    assert a["missing_months"] == []
    totals = item["totals"]
    assert {k: Decimal(str(v)) for k, v in totals.items() if k != "compared_symbol_ids"} == {
        "actual_proceeds": Decimal("4200.00"),
        "baseline_proceeds": Decimal("3780.00"),
        "difference": Decimal("420.00"),
        "difference_percent": Decimal("11.11"),
    }
    assert sorted(totals["compared_symbol_ids"]) == sorted([str(A.value), str(B.value)])


async def test_no_sales_is_an_empty_list_and_asks_marketdata_nothing(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [buy(date(2025, 5, 5), A, 10)]

    r = await logged_in_client.get(BASELINE)

    assert r.status_code == 200
    assert r.json() == {"items": [], "next_cursor": None}
    assert marketdata.calls == []


async def test_the_current_year_runs_to_this_month_and_a_month_without_a_close_is_not_yet(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 3, 1))  # a Sunday: March has no close yet
    portfolio.flows = [
        sell(date(2026, 1, 15), A, "10", "100"),
        sell(date(2026, 2, 16), A, "10", "100"),
    ]
    marketdata.closes = {A: [(date(2026, 1, 2), "100"), (date(2026, 2, 2), "50")]}

    [item] = (await logged_in_client.get(BASELINE)).json()["items"]

    assert (item["year"], item["first_month"], item["last_month"]) == (2026, 1, 3)
    a = by_symbol(item)[str(A.value)]
    assert a["missing_months"] == [{"month": 3, "reason": "not-yet"}]
    # EUR 2,000 over the two priced months: 10 + 20 shares of 1,000 each.
    assert Decimal(str(a["baseline_average_price"])) == Decimal("66.6667")


async def test_a_symbol_with_no_closes_shows_its_proceeds_and_stays_out_of_the_totals(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [sell(date(2025, 6, 5), A, "10", "100"), sell(date(2025, 6, 6), B, "5", "40")]
    marketdata.closes = {A: [(date(2025, 6, 2), "80"), (date(2025, 7, 1), "80")]}

    [item] = (await logged_in_client.get(BASELINE)).json()["items"]

    b = by_symbol(item)[str(B.value)]
    assert b["status"] == "no-closes"
    assert Decimal(str(b["actual_proceeds"])) == Decimal("200.00")
    assert b["baseline_proceeds"] is None and b["difference"] is None
    assert b["baseline_months"] == []
    assert {m["reason"] for m in b["missing_months"]} == {"no-close"}
    assert item["totals"]["compared_symbol_ids"] == [str(A.value)]
    assert Decimal(item["totals"]["actual_proceeds"]) == Decimal("1000.00")


async def test_a_year_with_sales_but_no_comparison_is_marked_and_has_no_zero_totals(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [sell(date(2025, 6, 6), B, "5", "40"), sell(date(2026, 1, 5), A, "1", "80")]
    marketdata.closes = {A: [(date(2026, 1, 2), "80")]}

    this_year, last_year = (await logged_in_client.get(BASELINE)).json()["items"]

    assert this_year["status"] == "compared"
    assert Decimal(this_year["totals"]["actual_proceeds"]) == Decimal("80.00")
    assert last_year["status"] == "no-comparison"
    assert last_year["totals"] == {
        "compared_symbol_ids": [],
        "actual_proceeds": None,
        "baseline_proceeds": None,
        "difference": None,
        "difference_percent": None,
    }
    assert Decimal(by_symbol(last_year)[str(B.value)]["actual_proceeds"]) == Decimal("200.00")


async def test_years_page_latest_first_with_one_marketdata_call_per_page(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    symbols = [symbol(n) for n in range(1, 6)]
    for year in (2023, 2024, 2025):
        portfolio.flows += [sell(date(year, 5, 5), s, "1", "100") for s in symbols]
    for s in symbols:
        marketdata.closes[s] = [(date(y, 5, 2), "90") for y in (2023, 2024, 2025)]

    first = (await logged_in_client.get(BASELINE, params={"limit": 2})).json()
    second = (
        await logged_in_client.get(BASELINE, params={"limit": 2, "cursor": first["next_cursor"]})
    ).json()

    assert [i["year"] for i in first["items"]] == [2025, 2024]
    assert [i["year"] for i in second["items"]] == [2023]
    assert second["next_cursor"] is None
    assert len(marketdata.calls) == 2
    assert all(len(ids) == 5 for ids, _ in marketdata.calls)


async def test_the_first_close_of_a_month_wins_over_a_later_one(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [sell(date(2025, 6, 20), A, "10", "100")]
    marketdata.closes = {A: [(date(2025, 6, 17), "70"), (date(2025, 6, 2), "80")]}

    [item] = (await logged_in_client.get(BASELINE)).json()["items"]

    a = by_symbol(item)[str(A.value)]
    assert Decimal(str(a["baseline_average_price"])) == Decimal("80.0000")


async def test_a_later_page_asks_marketdata_for_its_own_years_only(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [sell(date(y, 5, 5), A, "1", "100") for y in (2023, 2024, 2025)]
    marketdata.closes = {A: [(date(y, 5, 2), "90") for y in (2023, 2024, 2025)]}

    first = (await logged_in_client.get(BASELINE, params={"limit": 2})).json()
    await logged_in_client.get(BASELINE, params={"limit": 2, "cursor": first["next_cursor"]})

    assert [period for _, period in marketdata.calls] == [
        DateRange(date(2024, 1, 1), date(2025, 12, 31)),
        DateRange(date(2023, 1, 1), date(2023, 12, 31)),
    ]


async def test_sales_after_today_are_ignored(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 3, 10))
    portfolio.flows = [
        sell(date(2026, 2, 5), A, "10", "100"),
        sell(date(2026, 3, 11), A, "5", "100"),
        sell(date(2027, 1, 5), B, "5", "100"),
    ]
    marketdata.closes = {A: [(date(2026, 2, 2), "90")], B: [(date(2027, 1, 4), "90")]}

    body = (await logged_in_client.get(BASELINE)).json()

    [item] = body["items"]
    assert item["year"] == 2026
    assert list(by_symbol(item)) == [str(A.value)]
    assert Decimal(str(by_symbol(item)[str(A.value)]["actual_proceeds"])) == Decimal("1000.00")


async def test_sells_without_a_symbol_or_quantity_are_skipped(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [
        sell(date(2025, 5, 5), A, "10", "100"),
        replace(sell(date(2025, 5, 6), A, "1", "100"), symbol_id=None),
        replace(sell(date(2025, 5, 7), A, "1", "100"), quantity=None),
    ]
    marketdata.closes = {A: [(date(2025, 5, 2), "90")]}

    r = await logged_in_client.get(BASELINE)

    assert r.status_code == 200
    [item] = r.json()["items"]
    assert list(by_symbol(item)) == [str(A.value)]
    assert Decimal(str(by_symbol(item)[str(A.value)]["actual_proceeds"])) == Decimal("1000.00")


async def test_a_sale_that_rounds_to_zero_euros_does_not_break_the_baseline(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [
        sell(date(2025, 5, 5), A, "10", "100"),
        replace(sell(date(2025, 5, 6), B, "1", "100"), gross_amount=Decimal(0)),
    ]
    marketdata.closes = {A: [(date(2025, 5, 2), "90")], B: [(date(2025, 5, 2), "90")]}

    r = await logged_in_client.get(BASELINE)

    assert r.status_code == 200
    [item] = r.json()["items"]
    assert list(by_symbol(item)) == [str(A.value)]


async def test_a_zero_euro_sale_neither_starts_the_range_nor_counts_its_quantity(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    """Chosen behaviour: a EUR 0.00 sale is left out whole, so `first_month` comes from real
    sales only and the dust quantity is not in `shares_sold`."""
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [
        replace(
            sell(date(2025, 3, 5), B, "1", "100"),
            gross_amount=Decimal(0),
            quantity=Decimal("0.000001"),
        ),
        sell(date(2025, 10, 6), B, "5", "100"),
        sell(date(2025, 10, 7), A, "10", "100"),
    ]
    marketdata.closes = {
        A: month_closes(2025, ["90"] * 12),
        B: month_closes(2025, ["90"] * 12),
    }

    [item] = (await logged_in_client.get(BASELINE)).json()["items"]

    assert (item["first_month"], item["last_month"]) == (10, 12)
    b = by_symbol(item)[str(B.value)]
    assert b["shares_sold"] == "5.000000"
    assert Decimal(str(b["actual_proceeds"])) == Decimal("500.00")


async def test_a_year_with_only_zero_euro_sales_has_no_item(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [replace(sell(date(2025, 5, 6), B, "1", "100"), gross_amount=Decimal(0))]

    r = await logged_in_client.get(BASELINE)

    assert r.status_code == 200
    assert r.json()["items"] == []


async def test_a_non_euro_close_is_not_relabelled_as_euro(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [sell(date(2025, 5, 5), A, "10", "100")]
    marketdata.closes = {A: [(date(2025, 5, 2), "90")]}
    marketdata.currency = Currency("USD")

    r = await logged_in_client.get(BASELINE)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert body["type"] == "currency-not-supported"
    assert body["symbol_id"] == str(A.value)
    assert body["currency"] == "USD"
    assert body["detail"] == "IWDA is quoted in USD; the app handles EUR only."


async def test_a_split_after_the_sale_year_leaves_the_baseline_unchanged(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [sell(date(2025, 5, 5), A, "10", "100")]
    marketdata.closes = {A: [(date(2025, 5, 2), "90")]}
    # A later 1:10 split divides every adjusted close by 10; Quoted closes stay as traded.
    marketdata.adjusted = {A: [(date(2025, 5, 2), "9")]}

    r = await logged_in_client.get(BASELINE)

    assert r.status_code == 200
    symbol_item = by_symbol(r.json()["items"][0])[str(A.value)]
    assert Decimal(symbol_item["baseline_average_price"]) == Decimal("90")
    assert [Decimal(m["close"]) for m in symbol_item["baseline_months"]] == [Decimal("90")]


async def test_a_month_with_only_an_adjusted_close_is_a_missing_month(
    logged_in_client: AsyncClient,
    migrated_app: FastAPI,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
):
    today_is(migrated_app, date(2026, 1, 10))
    portfolio.flows = [sell(date(2025, 5, 5), A, "10", "100")]
    marketdata.closes = {A: [(date(2025, 5, 2), "90")]}
    marketdata.adjusted = {A: [(date(2025, 5, 2), "9"), (date(2025, 6, 2), "9")]}

    r = await logged_in_client.get(BASELINE)

    assert r.status_code == 200
    symbol_item = by_symbol(r.json()["items"][0])[str(A.value)]
    assert [m["month"] for m in symbol_item["baseline_months"]] == [5]
    assert 6 in [m["month"] for m in symbol_item["missing_months"]]


@pytest.mark.parametrize(
    "params", [{"cursor": "not-a-cursor"}, {"cursor": "MQ=="}, {"limit": 0}, {"limit": 101}]
)
async def test_a_bad_cursor_or_limit_is_a_422_problem(
    logged_in_client: AsyncClient,
    portfolio: FakePortfolio,
    marketdata: FakeMarketdata,
    params: dict[str, str | int],
):
    r = await logged_in_client.get(BASELINE, params=params)

    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")


async def test_a_session_is_required(client: AsyncClient):
    assert (await client.get(BASELINE)).status_code == 401

"""The Box 3 estimate query (spec 07, seam a): fakes of the shares held, the rates and the
close prices. Expected figures are the hand-worked examples of Grill Decision 12, made-up rates
typed by hand."""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.platform.clock import FixedClock
from app.shared_kernel import DateRange, Money, SymbolId
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.taxation.application.ports.outbound.symbol_names import SymbolLabel
from app.taxation.application.queries.box3_estimate import EstimateBox3, NoTaxReason
from app.taxation.domain.box3_estimate import DatedClose
from app.taxation.domain.box3_rates import EUR, Box3Rates, InvalidBox3RatesError
from tests.taxation.support import FakeClosePrices, FakeRates, FakeSymbolNames

NOW = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
VWCE = SymbolId(UUID(int=1001))
AGGH = SymbolId(UUID(int=1002))


def eur(amount: str) -> Money:
    return Money(Decimal(amount), EUR)


def rates(
    year: int = 2026,
    *,
    allowance: str = "57000",
    partner: bool = False,
    allocation: str | None = None,
) -> Box3Rates:
    return Box3Rates.define(
        year=year,
        deemed_return=Decimal("0.0604"),
        allowance_per_person=eur(allowance),
        rate=Decimal("0.36"),
        fiscal_partner=partner,
        owners_allocation=None if allocation is None else Decimal(allocation),
        latest_year=2027,
    )


class FakeSharesHeld:
    def __init__(self, shares: Mapping[SymbolId, Decimal], first: int | None = 2025) -> None:
        self._shares = shares
        self._first = first
        self.asked: list[date] = []

    async def first_year(self) -> int | None:
        return self._first

    async def shares_before(self, day: date) -> Mapping[SymbolId, Decimal]:
        self.asked.append(day)
        return self._shares


LABELS = {
    VWCE: SymbolLabel(
        name="Vanguard FTSE All-World",
        ticker="VWCE",
        currency=Currency("EUR"),
        isin=ISIN("ZZTEST001002"),
    ),
    AGGH: SymbolLabel(
        name="iShares Global Agg Bond",
        ticker="AGGH",
        currency=Currency("EUR"),
        isin=ISIN("ZZTEST002000"),
    ),
}


def close(day: date, price: str) -> DatedClose:
    return DatedClose(day, Decimal(price))


def estimate_box3(
    shares: Mapping[SymbolId, Decimal],
    closes: Mapping[SymbolId, Sequence[DatedClose]],
    *known: Box3Rates,
    first: int | None = 2025,
    names: FakeSymbolNames | None = None,
) -> tuple[EstimateBox3, FakeSharesHeld, FakeClosePrices]:
    held, prices = FakeSharesHeld(shares, first), FakeClosePrices(closes)
    symbols = names or FakeSymbolNames(LABELS)
    return EstimateBox3(held, FakeRates(*known), prices, symbols, FixedClock(NOW)), held, prices


# Value on 1 January 2026 of €182,400: 1,000 VWCE at 120.00 plus 500 AGGH at 124.80.
SHARES = {VWCE: Decimal("1000"), AGGH: Decimal("500")}
CLOSES = {
    VWCE: [close(date(2025, 12, 30), "119.50"), close(date(2025, 12, 31), "120.00")],
    AGGH: [close(date(2025, 12, 31), "124.80")],
}


async def test_hand_worked_example_without_a_partner():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates())

    result = await query(2026)

    assert result.value_on_1_january == eur("182400.00")
    assert result.household_allowance == eur("57000.00")
    assert result.base == eur("125400.00")
    assert result.household_tax == eur("2726.70")
    assert result.owners_share == eur("2726.70")
    assert result.rates == rates()
    assert result.no_tax_reason is None


async def test_hand_worked_example_with_a_fiscal_partner_and_half_the_allocation():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates(partner=True, allocation="0.5"))

    result = await query(2026)

    assert result.household_allowance == eur("114000.00")
    assert result.base == eur("68400.00")
    assert result.household_tax == eur("1487.29")
    assert result.owners_share == eur("743.64")


async def test_an_allowance_above_the_value_gives_no_tax():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates(allowance="200000"))

    result = await query(2026)

    assert result.base == eur("0.00")
    assert result.household_tax == eur("0.00")
    assert result.owners_share == eur("0.00")
    assert result.no_tax_reason is None


async def test_the_breakdown_uses_each_symbols_last_close_on_or_before_1_january():
    query, held, prices = estimate_box3(
        {VWCE: Decimal("2.5")},
        {
            VWCE: [
                close(date(2025, 11, 28), "90.00"),  # outside the 7 days before 1 January
                close(date(2025, 12, 31), "120.12345"),
                close(date(2026, 1, 2), "130.00"),  # after 1 January
            ]
        },
        rates(),
    )

    result = await query(2026)

    assert held.asked == [date(2026, 1, 1)]
    assert prices.calls == [([VWCE], DateRange(date(2025, 12, 25), date(2026, 1, 1)))]
    [line] = result.lines
    assert line.symbol_id == VWCE
    assert line.shares == Decimal("2.5")
    assert line.price == Decimal("120.1234")
    assert line.price_date == date(2025, 12, 31)
    assert line.value == eur("300.31")
    assert result.value_date == date(2026, 1, 1)
    assert result.value_on_1_january == eur("300.31")


async def test_a_close_on_1_january_itself_is_used():
    query, _, _ = estimate_box3(
        {VWCE: Decimal("10")},
        {VWCE: [close(date(2025, 12, 31), "100"), close(date(2026, 1, 1), "101")]},
        rates(),
    )

    [line] = (await query(2026)).lines

    assert line.price_date == date(2026, 1, 1)
    assert line.value == eur("1010.00")


async def test_a_year_without_rates_shows_the_value_but_no_tax():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates(2025))

    result = await query(2026)

    assert result.value_on_1_january == eur("182400.00")
    assert len(result.lines) == 2
    assert result.rates is None
    assert result.no_tax_reason is NoTaxReason.NO_RATES
    assert result.household_allowance is None
    assert result.base is None
    assert result.household_tax is None
    assert result.owners_share is None


async def test_a_held_symbol_without_a_close_means_price_missing_and_no_tax():
    query, _, _ = estimate_box3(SHARES, {VWCE: CLOSES[VWCE]}, rates())

    result = await query(2026)

    missing = next(line for line in result.lines if line.symbol_id == AGGH)
    assert (missing.price, missing.price_date, missing.value) == (None, None, None)
    assert missing.shares == Decimal("500")
    assert result.value_on_1_january == eur("120000.00")
    assert result.rates == rates()
    assert result.no_tax_reason is NoTaxReason.PRICE_MISSING
    assert result.base is None
    assert result.household_tax is None
    assert result.owners_share is None


async def test_a_year_before_the_first_transaction_is_worth_zero():
    query, _, prices = estimate_box3({}, CLOSES, rates(2020))

    result = await query(2020)

    assert result.value_on_1_january == eur("0.00")
    assert result.lines == ()
    assert prices.calls == []
    assert result.household_tax == eur("0.00")
    assert result.owners_share == eur("0.00")


@pytest.mark.parametrize("year", [1999, 2028])
async def test_a_year_out_of_range_is_refused(year: int):
    query, _, _ = estimate_box3(SHARES, CLOSES)

    with pytest.raises(InvalidBox3RatesError) as refused:
        await query(year)

    assert refused.value.field == "year"


async def test_next_year_is_answered():
    query, _, _ = estimate_box3({}, {})

    assert (await query(2027)).year == 2027


async def test_each_line_carries_its_symbols_name_and_ticker_from_one_batched_read():
    names = FakeSymbolNames(LABELS)
    query, _, _ = estimate_box3(SHARES, CLOSES, rates(), names=names)

    result = await query(2026)

    by_symbol = {line.symbol_id: (line.name, line.ticker) for line in result.lines}
    assert by_symbol == {
        VWCE: ("Vanguard FTSE All-World", "VWCE"),
        AGGH: ("iShares Global Agg Bond", "AGGH"),
    }
    assert names.calls == [[VWCE, AGGH]]


async def test_a_symbol_unknown_to_market_data_has_no_name_or_ticker():
    query, _, _ = estimate_box3({VWCE: Decimal("1")}, {}, rates(), names=FakeSymbolNames({}))

    [line] = (await query(2026)).lines

    assert (line.name, line.ticker) == (None, None)


async def test_no_holdings_means_no_name_read():
    names = FakeSymbolNames(LABELS)
    query, _, _ = estimate_box3({}, {}, rates(), names=names)

    await query(2026)

    assert names.calls == []


@pytest.mark.parametrize("first", [2019, None])
async def test_the_first_year_is_the_earliest_holding_movement_year_or_none(first: int | None):
    query, _, _ = estimate_box3(SHARES, CLOSES, rates(), first=first)

    assert (await query(2026)).first_year == first


@pytest.mark.parametrize("year", [2025, 2026, 2027])
async def test_the_last_year_is_next_year_by_the_clock_reached_or_not(year: int):
    query, _, _ = estimate_box3(SHARES, CLOSES, rates())

    assert (await query(year)).last_year == 2027


async def test_lines_are_rounded_on_their_own_so_they_can_differ_from_the_total_by_a_cent():
    query, _, _ = estimate_box3(
        {VWCE: Decimal("1"), AGGH: Decimal("1")},
        {VWCE: [close(date(2025, 12, 31), "0.0050")], AGGH: [close(date(2025, 12, 31), "0.0050")]},
        rates(),
    )

    result = await query(2026)

    assert [line.value for line in result.lines] == [eur("0.00"), eur("0.00")]
    assert result.value_on_1_january == eur("0.01")


async def test_each_line_carries_its_symbols_isin():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates())

    result = await query(2026)

    assert {line.symbol_id: line.isin for line in result.lines} == {
        VWCE: ISIN("ZZTEST001002"),
        AGGH: ISIN("ZZTEST002000"),
    }


async def test_a_symbol_unknown_to_market_data_has_no_isin():
    query, _, _ = estimate_box3({VWCE: Decimal("1")}, {}, rates(), names=FakeSymbolNames({}))

    [line] = (await query(2026)).lines

    assert line.isin is None


async def test_the_deemed_return_amount_is_the_base_times_the_deemed_return():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates())

    result = await query(2026)

    assert result.deemed_return_amount == eur("7574.16")  # 125,400 x 0.0604


async def test_the_deemed_return_amount_is_household_wide_with_a_partner():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates(partner=True, allocation="0.5"))

    assert (await query(2026)).deemed_return_amount == eur("4131.36")  # 68,400 x 0.0604


async def test_there_is_no_deemed_return_amount_without_a_tax_figure():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates(2025))

    assert (await query(2026)).deemed_return_amount is None


async def test_a_1_january_not_reached_gives_that_state_not_an_error():
    query, held, prices = estimate_box3(SHARES, CLOSES, rates(2027))

    result = await query(2027)

    assert result.value_date_reached is False
    assert result.no_tax_reason is NoTaxReason.DATE_NOT_REACHED
    assert result.lines == ()
    assert result.value_on_1_january == eur("0.00")
    assert result.rates == rates(2027)
    assert result.base is None
    assert result.household_tax is None
    assert result.deemed_return_amount is None
    assert held.asked == []
    assert prices.calls == []


async def test_a_1_january_already_reached_is_flagged_reached():
    query, _, _ = estimate_box3(SHARES, CLOSES, rates())

    assert (await query(2026)).value_date_reached is True


async def test_today_being_1_january_counts_as_reached():
    held, prices = FakeSharesHeld(SHARES), FakeClosePrices(CLOSES)
    new_year = FixedClock(datetime(2027, 1, 1, 9, 0, tzinfo=UTC))
    query = EstimateBox3(held, FakeRates(rates(2027)), prices, FakeSymbolNames(LABELS), new_year)

    assert (await query(2027)).value_date_reached is True

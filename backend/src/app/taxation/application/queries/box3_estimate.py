"""Query: the Box 3 estimate for a year (spec 07).

Shares held come from Taxation's holding movements, Quoted closes from one Market Data batch read
over the 7 days before 1 January and 1 January itself, and the rates from the year's Box 3 rates.
Figures are rounded once, here (ADR 0004): money 2 dp, prices 4 dp, shares 6 dp.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from app.shared_kernel.clock import Clock
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money, round_price, round_quantity
from app.shared_kernel.symbol_id import SymbolId
from app.taxation.application.ports.outbound.box3_rates import Box3RatesReader
from app.taxation.application.ports.outbound.close_prices import ClosePrices
from app.taxation.application.ports.outbound.holding_movements import SharesHeldReader
from app.taxation.application.ports.outbound.symbol_names import SymbolLabel, SymbolNames
from app.taxation.domain.box3_estimate import (
    Box3Estimate,
    DatedClose,
    SymbolValue,
    ValueOn1January,
    box3_estimate,
    value_on_1_january,
)
from app.taxation.domain.box3_rates import Box3Rates, require_year

PRICE_WINDOW_DAYS = 7
"""A Symbol's last Quoted close on 1 January or in the 7 days before it is used (spec 13)."""


class CurrencyNotSupportedError(Exception):
    """A held Symbol is quoted in a currency other than EUR; the app handles EUR only."""

    def __init__(self, symbol_id: SymbolId, ticker: str, currency: Currency) -> None:
        super().__init__(f"{ticker} is quoted in {currency}; the app handles EUR only.")
        self.symbol_id = symbol_id
        self.currency = currency


EUR_CURRENCY = Currency("EUR")


class NoTaxReason(StrEnum):
    """Why the estimate shows no tax. 1 January not reached wins, then no rates."""

    DATE_NOT_REACHED = "date_not_reached"
    NO_RATES = "no_rates"
    PRICE_MISSING = "price_missing"


@dataclass(frozen=True, slots=True)
class Box3EstimateLine:
    """One Symbol's line: its name and ticker (`None` when Market Data does not know the Symbol),
    ISIN, shares held, the price used and its day, and the value. Price, day and value are `None`
    when the price is missing."""

    symbol_id: SymbolId
    name: str | None
    ticker: str | None
    isin: ISIN | None
    shares: Decimal
    price: Decimal | None
    price_date: date | None
    value: Money | None


@dataclass(frozen=True, slots=True)
class Box3EstimateView:
    """The estimate for `year`, rounded. Without rates or with a price missing, the tax figures
    are `None` and `no_tax_reason` says why; the value and its lines are always there. Every
    figure is rounded on its own, so the lines can differ from the total by a cent.
    `last_year` is next year by the Clock: the newest year the estimate accepts."""

    year: int
    first_year: int | None
    last_year: int
    value_date: date
    value_date_reached: bool
    value_on_1_january: Money
    lines: tuple[Box3EstimateLine, ...]
    rates: Box3Rates | None
    household_allowance: Money | None
    base: Money | None
    deemed_return_amount: Money | None
    household_tax: Money | None
    owners_share: Money | None
    no_tax_reason: NoTaxReason | None


def _rounded(money: Money) -> Money:
    return Money(round_money(money.amount), money.currency)


def _line(line: SymbolValue, label: SymbolLabel | None) -> Box3EstimateLine:
    price, value = line.price, line.value
    return Box3EstimateLine(
        symbol_id=line.symbol_id,
        name=None if label is None else label.name,
        ticker=None if label is None else label.ticker,
        isin=None if label is None else label.isin,
        shares=round_quantity(line.shares),
        price=None if price is None else round_price(price.close),
        price_date=None if price is None else price.day,
        value=None if value is None else _rounded(value),
    )


@dataclass(frozen=True, slots=True)
class TaxFigures:
    """The rounded tax figures; every one is `None` when there is no estimate."""

    household_allowance: Money | None
    base: Money | None
    deemed_return_amount: Money | None
    household_tax: Money | None
    owners_share: Money | None

    @classmethod
    def of(cls, estimate: Box3Estimate | None) -> TaxFigures:
        if estimate is None:
            return cls(None, None, None, None, None)
        return cls(
            household_allowance=_rounded(estimate.household_allowance),
            base=_rounded(estimate.base),
            deemed_return_amount=_rounded(estimate.deemed_return_amount),
            household_tax=_rounded(estimate.household_tax),
            owners_share=_rounded(estimate.owners_share),
        )


def _reason(rates: Box3Rates | None, value: ValueOn1January) -> NoTaxReason | None:
    if rates is None:
        return NoTaxReason.NO_RATES
    if value.price_missing:
        return NoTaxReason.PRICE_MISSING
    return None


def _require_euro(labels: Mapping[SymbolId, SymbolLabel]) -> None:
    for symbol_id, label in labels.items():
        if label.currency != EUR_CURRENCY:
            raise CurrencyNotSupportedError(symbol_id, label.ticker, label.currency)


class EstimateBox3:
    def __init__(
        self,
        shares: SharesHeldReader,
        rates: Box3RatesReader,
        prices: ClosePrices,
        names: SymbolNames,
        clock: Clock,
    ) -> None:
        self._shares = shares
        self._rates = rates
        self._prices = prices
        self._names = names
        self._clock = clock

    async def __call__(self, year: int) -> Box3EstimateView:
        """Raises `CurrencyNotSupportedError` for a held Symbol quoted in another currency and
        `InvalidBox3RatesError` (field `year`) for a year before 2000 or after next
        year."""
        today = self._clock.today()
        require_year(year, today.year + 1)
        jan_1 = date(year, 1, 1)
        if jan_1 > today:
            return await self._not_reached(year, today.year + 1)
        shares = await self._shares.shares_before(jan_1)
        labels: Mapping[SymbolId, SymbolLabel] = (
            await self._names.labels(list(shares)) if shares else {}
        )
        _require_euro(labels)
        period = DateRange(jan_1 - timedelta(days=PRICE_WINDOW_DAYS), jan_1)
        closes: Mapping[SymbolId, Sequence[DatedClose]] = (
            await self._prices.series(list(shares), period) if shares else {}
        )
        value = value_on_1_january(year, shares, closes)
        rates = await self._rates.get(year)
        reason = _reason(rates, value)
        estimate = box3_estimate(value.value, rates) if rates and reason is None else None
        tax = TaxFigures.of(estimate)
        return Box3EstimateView(
            year=year,
            first_year=await self._shares.first_year(),
            last_year=today.year + 1,
            value_date=jan_1,
            value_date_reached=True,
            value_on_1_january=_rounded(value.value),
            lines=tuple(_line(line, labels.get(line.symbol_id)) for line in value.lines),
            rates=rates,
            no_tax_reason=reason,
            household_allowance=tax.household_allowance,
            base=tax.base,
            deemed_return_amount=tax.deemed_return_amount,
            household_tax=tax.household_tax,
            owners_share=tax.owners_share,
        )

    async def _not_reached(self, year: int, last_year: int) -> Box3EstimateView:
        """1 January is still ahead: no holdings or prices are read, the rates are given."""
        tax = TaxFigures.of(None)
        return Box3EstimateView(
            year=year,
            first_year=await self._shares.first_year(),
            last_year=last_year,
            value_date=date(year, 1, 1),
            value_date_reached=False,
            value_on_1_january=Money(Decimal("0.00"), EUR_CURRENCY),
            lines=(),
            rates=await self._rates.get(year),
            no_tax_reason=NoTaxReason.DATE_NOT_REACHED,
            household_allowance=tax.household_allowance,
            base=tax.base,
            deemed_return_amount=tax.deemed_return_amount,
            household_tax=tax.household_tax,
            owners_share=tax.owners_share,
        )

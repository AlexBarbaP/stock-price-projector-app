"""The pure planning function `plan_withdrawals` and its value types (spec 10, Grill Decisions
1-4 and 6-9).

No I/O, no clock, no other module: the use case passes today's (Europe/Amsterdam) date, the
year's target and withdrawals, the holdings with today's valuations, the thresholds and the
scaling, and gets back the month-by-month Withdrawal plan for the calendar year.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_FLOOR, Decimal
from enum import StrEnum

from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.portfolio_label import (
    SCORE_LIMIT,
    LabelThresholds,
    ValuationLabel,
    ValuationScaling,
    weighted_score,
)

DECEMBER = 12
EUR = Currency("EUR")
_CENT = Decimal("0.01")


class PlanMonthKind(StrEnum):
    PAST = "past"
    CURRENT = "current"
    FUTURE = "future"


class SkipReason(StrEnum):
    """Why an ETF gets no Suggested sale in a Plan month."""

    UNDERPRICED = "underpriced"
    NO_VALUATION = "no-valuation"
    NO_LIMIT_PRICE = "no-limit-price"
    NO_SHARES = "no-shares"


class NothingToSellReason(StrEnum):
    """Why a current or future Plan month suggests no sale."""

    NO_VALUATION = "no-valuation"
    """No held ETF has a score and a value, so there is no Portfolio label."""
    TARGET_REACHED = "target-reached"
    """Nothing of the Yearly target is left to withdraw."""
    PORTFOLIO_UNDERPRICED = "portfolio-underpriced"
    """The Portfolio label is underpriced and its multiplier makes the amount zero."""
    SCALED_TO_ZERO = "scaled-to-zero"
    """The scaling for the (not underpriced) Portfolio label makes the amount zero."""
    MONTH_COVERED = "month-covered"
    """What was withdrawn this month already covers the month's amount."""
    NO_ELIGIBLE_ETF = "no-eligible-etf"
    """Every ETF is skipped (see the month's skipped ETFs)."""
    BELOW_ONE_SHARE = "below-one-share"
    """The amount to sell is less than one whole share of any eligible ETF."""


def _same_currency(currency: Currency, *amounts: Money | None) -> None:
    for amount in amounts:
        if amount is not None and amount.currency != currency:
            raise InvalidValueError(f"expected {currency}, got {amount.currency}")


def _check_month(month: int) -> None:
    if not 1 <= month <= DECEMBER:
        raise InvalidValueError(f"month must be 1..12, got {month}")


def _is_whole(quantity: Decimal) -> bool:
    return quantity.is_finite() and quantity == quantity.to_integral_value()


def _has_cents_only(amount: Decimal) -> bool:
    return amount == amount.quantize(_CENT)


@dataclass(frozen=True, slots=True)
class WithdrawnInMonth:
    """Net sale proceeds and dividends received in one month of the Withdrawal year."""

    month: int
    sales: Money
    dividends: Money | None = None

    def __post_init__(self) -> None:
        _check_month(self.month)
        _same_currency(self.sales.currency, self.dividends)
        if self.sales.amount < 0 or (self.dividends is not None and self.dividends.amount < 0):
            raise InvalidValueError("withdrawn amounts must be >= 0")

    def counted(self, dividends_count: bool) -> Money:
        """What counts as withdrawn: the sales, plus the dividends when the flag is on."""
        if dividends_count and self.dividends is not None:
            return self.sales + self.dividends
        return self.sales


@dataclass(frozen=True, slots=True)
class PlanHolding:
    """One held ETF with its holding value and today's 1-month valuation from the target source.

    `value` (shares x latest price) is None while the price is missing; `score` and `label` are
    both present or both absent; `high_target` is the unrounded 1-month high target.
    """

    symbol_id: SymbolId
    shares: Decimal
    value: Money | None
    score: int | None
    label: ValuationLabel | None
    high_target: Money | None

    def __post_init__(self) -> None:
        if not self.shares.is_finite() or self.shares <= 0:
            raise InvalidValueError("a held ETF has shares > 0")
        if self.value is not None and self.value.amount < 0:
            raise InvalidValueError("holding value must be >= 0")
        if (self.score is None) != (self.label is None):
            raise InvalidValueError("score and label come together")
        if self.score is not None and not -SCORE_LIMIT <= self.score <= SCORE_LIMIT:
            raise InvalidValueError("score must be within -100..100")
        if self.high_target is not None and self.high_target.amount <= 0:
            raise InvalidValueError("high target must be > 0")

    @property
    def whole_shares(self) -> Decimal:
        """Only whole shares can be sold; a fractional part is never suggested."""
        return self.shares.to_integral_value(rounding=ROUND_FLOOR)

    @property
    def limit_price(self) -> Money | None:
        """The high target rounded down to the cent; None when absent or below one cent."""
        if self.high_target is None:
            return None
        cents = self.high_target.amount.quantize(_CENT, rounding=ROUND_FLOOR)
        return Money(cents, self.high_target.currency) if cents > 0 else None


@dataclass(frozen=True, slots=True)
class PlanInputs:
    """Everything `plan_withdrawals` needs; the year is `today`'s year."""

    today: date
    target: Money
    withdrawn: tuple[WithdrawnInMonth, ...]
    dividends_count: bool
    holdings: tuple[PlanHolding, ...]
    thresholds: LabelThresholds
    scaling: ValuationScaling

    def __post_init__(self) -> None:
        if self.target.currency != EUR or self.target.amount < 0:
            raise InvalidValueError("the Yearly target is in EUR and >= 0")
        currency = self.target.currency
        months = [w.month for w in self.withdrawn]
        if len(set(months)) != len(months):
            raise InvalidValueError("one withdrawn entry per month")
        if any(month > self.today.month for month in months):
            raise InvalidValueError("nothing can be withdrawn in a month after today")
        symbols = {h.symbol_id for h in self.holdings}
        if len(symbols) != len(self.holdings):
            raise InvalidValueError("one holding per Symbol")
        for w in self.withdrawn:
            _same_currency(currency, w.sales, w.dividends)
        for h in self.holdings:
            _same_currency(currency, h.value, h.high_target)


@dataclass(frozen=True, slots=True)
class SuggestedSale:
    """Sell `shares` whole shares of a Symbol with a limit order at `limit_price` (cents)."""

    symbol_id: SymbolId
    shares: Decimal
    limit_price: Money

    def __post_init__(self) -> None:
        if not _is_whole(self.shares) or self.shares <= 0:
            raise InvalidValueError("a Suggested sale is a whole number of shares > 0")
        if self.limit_price.amount <= 0 or not _has_cents_only(self.limit_price.amount):
            raise InvalidValueError("the limit price is > 0 and in whole cents")

    @property
    def amount(self) -> Money:
        """Planned proceeds: shares x limit price, no fee estimate (Grill Decision 6)."""
        return self.limit_price * self.shares


@dataclass(frozen=True, slots=True)
class SkippedEtf:
    symbol_id: SymbolId
    reason: SkipReason


def _total(amounts: Iterable[Money], currency: Currency) -> Money:
    total = Money.zero(currency)
    for amount in amounts:
        total += amount
    return total


@dataclass(frozen=True, slots=True)
class PlanMonth:
    """One month of the Withdrawal plan.

    A past month shows only what was withdrawn. The current and future months carry the scaled
    `amount`, the `still_to_sell` part of it (the current month minus what is already withdrawn
    in it), the Suggested sales, the skipped ETFs and, with no sale, the reason.
    """

    month: int
    kind: PlanMonthKind
    withdrawn: Money
    amount: Money | None = None
    still_to_sell: Money | None = None
    sales: tuple[SuggestedSale, ...] = ()
    skipped: tuple[SkippedEtf, ...] = ()
    nothing_to_sell: NothingToSellReason | None = None

    def __post_init__(self) -> None:
        _check_month(self.month)
        _same_currency(self.withdrawn.currency, self.amount, self.still_to_sell)
        _same_currency(self.withdrawn.currency, *(s.limit_price for s in self.sales))
        if self.kind is PlanMonthKind.PAST:
            self._check_past()
        else:
            self._check_planned()

    def _check_past(self) -> None:
        planned = (self.amount, self.still_to_sell, self.nothing_to_sell)
        if any(x is not None for x in planned) or self.sales or self.skipped:
            raise InvalidValueError("a past month shows only what was withdrawn")

    def _check_planned(self) -> None:
        if self.amount is None or self.still_to_sell is None:
            raise InvalidValueError("a current or future month has an amount")
        if self.kind is PlanMonthKind.FUTURE and self.withdrawn.amount != 0:
            raise InvalidValueError("nothing is withdrawn in a future month")
        if self.amount.amount < 0 or not Money.zero(self.amount.currency) <= self.still_to_sell:
            raise InvalidValueError("amounts are >= 0")
        if self.still_to_sell > self.amount or self.planned_proceeds > self.still_to_sell:
            raise InvalidValueError("planned proceeds <= still to sell <= amount")
        if (self.nothing_to_sell is None) == (not self.sales):
            raise InvalidValueError("a month with no sale says why, and only then")
        if len({s.symbol_id for s in self.sales}) != len(self.sales):
            raise InvalidValueError("one Suggested sale per Symbol per month")

    @property
    def planned_proceeds(self) -> Money:
        return _total((s.amount for s in self.sales), self.withdrawn.currency)

    @property
    def shortfall(self) -> Money:
        """What no ETF could cover of the amount still to sell; zero for a past month."""
        if self.still_to_sell is None:
            return Money.zero(self.withdrawn.currency)
        return self.still_to_sell - self.planned_proceeds


@dataclass(frozen=True, slots=True)
class Plan:
    """The Withdrawal plan for one calendar year, January to December, as of `today`."""

    today: date
    target: Money
    portfolio_score: int | None
    portfolio_label: ValuationLabel | None
    multiplier: Decimal | None
    months: tuple[PlanMonth, ...]

    def __post_init__(self) -> None:
        if [m.month for m in self.months] != list(range(1, DECEMBER + 1)):
            raise InvalidValueError("a plan has the twelve months in order")
        current = self.today.month
        for m in self.months:
            expected = (
                PlanMonthKind.PAST
                if m.month < current
                else PlanMonthKind.CURRENT
                if m.month == current
                else PlanMonthKind.FUTURE
            )
            if m.kind is not expected:
                raise InvalidValueError(f"month {m.month} must be {expected}")
        present = {self.portfolio_score is None, self.portfolio_label is None}
        if len(present) != 1 or (self.multiplier is None) != (self.portfolio_label is None):
            raise InvalidValueError("score, Portfolio label and multiplier come together")

    @property
    def year(self) -> int:
        return self.today.year

    @property
    def withdrawn_so_far(self) -> Money:
        return _total((m.withdrawn for m in self.months), self.target.currency)

    @property
    def projected_year_end(self) -> Money:
        """Withdrawn so far plus the planned proceeds of the current and later months."""
        planned = _total((m.planned_proceeds for m in self.months), self.target.currency)
        return self.withdrawn_so_far + planned

    @property
    def shortfall(self) -> Money:
        """How far the projected year-end total falls short of the Yearly target (not carried)."""
        gap = self.target - self.projected_year_end
        return gap if gap.amount > 0 else Money.zero(self.target.currency)


# --- the planning function ---------------------------------------------------------------


def _sale_order(holdings: Iterable[PlanHolding]) -> list[PlanHolding]:
    """Highest score first; ties by higher holding value, then SymbolId (Grill Decision 2)."""

    def key(h: PlanHolding) -> tuple[int, Decimal, str]:
        score = h.score if h.score is not None else -SCORE_LIMIT - 1
        value = h.value.amount if h.value is not None else Decimal(-1)
        return (-score, -value, str(h.symbol_id))

    return sorted(holdings, key=key)


def _skip_reason(holding: PlanHolding, whole_shares_left: Decimal) -> SkipReason | None:
    if holding.score is None:
        return SkipReason.NO_VALUATION
    if holding.label is ValuationLabel.UNDERPRICED:
        return SkipReason.UNDERPRICED
    if holding.limit_price is None:
        return SkipReason.NO_LIMIT_PRICE
    if whole_shares_left < 1:
        return SkipReason.NO_SHARES
    return None


@dataclass(frozen=True, slots=True)
class _Allocation:
    sales: tuple[SuggestedSale, ...]
    skipped: tuple[SkippedEtf, ...]
    eligible: int


def _allocate(
    still_to_sell: Money, ordered: list[PlanHolding], shares_left: dict[SymbolId, Decimal]
) -> _Allocation:
    """Split the amount over the eligible ETFs in order: whole shares at the limit price, the
    euro remainder to the next ETF. Updates `shares_left` with the planned shares."""
    sales: list[SuggestedSale] = []
    skipped: list[SkippedEtf] = []
    eligible = 0
    remaining = still_to_sell
    for holding in ordered:
        reason = _skip_reason(holding, shares_left[holding.symbol_id])
        if reason is not None:
            skipped.append(SkippedEtf(holding.symbol_id, reason))
            continue
        eligible += 1
        limit = holding.limit_price
        if limit is None:  # pragma: no cover - _skip_reason returned NO_LIMIT_PRICE
            continue
        affordable = (remaining.amount / limit.amount).to_integral_value(rounding=ROUND_FLOOR)
        shares = min(affordable, shares_left[holding.symbol_id])
        if shares > 0:
            sale = SuggestedSale(holding.symbol_id, shares, limit)
            sales.append(sale)
            shares_left[holding.symbol_id] -= shares
            remaining -= sale.amount
    return _Allocation(tuple(sales), tuple(skipped), eligible)


@dataclass(frozen=True, slots=True)
class _MonthState:
    remaining: Money
    """`R`: what is still to withdraw this year at the start of the month."""
    amount: Money
    still_to_sell: Money
    multiplier: Decimal | None


def _nothing_reason(
    state: _MonthState, label: ValuationLabel | None, allocation: _Allocation
) -> NothingToSellReason | None:
    if allocation.sales:
        return None
    if state.remaining.amount == 0:
        return NothingToSellReason.TARGET_REACHED
    if label is None:
        return NothingToSellReason.NO_VALUATION
    if state.amount.amount == 0 and state.multiplier == 0:
        if label is ValuationLabel.UNDERPRICED:
            return NothingToSellReason.PORTFOLIO_UNDERPRICED
        return NothingToSellReason.SCALED_TO_ZERO
    if state.still_to_sell.amount == 0:
        return NothingToSellReason.MONTH_COVERED
    if allocation.eligible == 0:
        return NothingToSellReason.NO_ELIGIBLE_ETF
    return NothingToSellReason.BELOW_ONE_SHARE


def _month_amount(remaining: Money, multiplier: Decimal | None, months_left: int) -> Money:
    """`round_money(min(R x multiplier / n, R))`: multiply before dividing, half-even."""
    if multiplier is None:
        return Money.zero(remaining.currency)
    scaled = remaining.amount * multiplier / months_left
    return Money(round_money(min(scaled, remaining.amount)), remaining.currency)


def _clamp_zero(amount: Money) -> Money:
    return amount if amount.amount > 0 else Money.zero(amount.currency)


def _portfolio_score(holdings: Iterable[PlanHolding]) -> int | None:
    return weighted_score(
        (h.value.amount, h.score) for h in holdings if h.value is not None and h.score is not None
    )


def _withdrawn_by_month(inputs: PlanInputs) -> Mapping[int, Money]:
    zero = Money.zero(inputs.target.currency)
    counted = {w.month: w.counted(inputs.dividends_count) for w in inputs.withdrawn}
    return {month: counted.get(month, zero) for month in range(1, DECEMBER + 1)}


def plan_withdrawals(inputs: PlanInputs) -> Plan:
    """The Withdrawal plan for `inputs.today`'s year (Grill Decision 8).

    `R = max(0, target - withdrawn before this month)`; each month from the current one to
    December gets `round_money(min(R x multiplier / n, R))` with `n` months left; the current
    month sells only what exceeds what is already withdrawn in it. The amount is split over the
    eligible ETFs by score; then `R` drops by the month's withdrawals and planned proceeds, so a
    shortfall spreads over the months left and nothing is carried past December.
    """
    current = inputs.today.month
    withdrawn = _withdrawn_by_month(inputs)
    score = _portfolio_score(inputs.holdings)
    label = inputs.thresholds.classify(score) if score is not None else None
    multiplier = inputs.scaling.multiplier(label) if label is not None else None
    ordered = _sale_order(inputs.holdings)
    shares_left = {h.symbol_id: h.whole_shares for h in inputs.holdings}

    months = [PlanMonth(k, PlanMonthKind.PAST, withdrawn[k]) for k in range(1, current)]
    withdrawn_before = _total((m.withdrawn for m in months), inputs.target.currency)
    remaining = _clamp_zero(inputs.target - withdrawn_before)
    for k in range(current, DECEMBER + 1):
        withdrawn_now = withdrawn[k]
        amount = _month_amount(remaining, multiplier, DECEMBER + 1 - k)
        state = _MonthState(remaining, amount, _clamp_zero(amount - withdrawn_now), multiplier)
        allocation = _allocate(state.still_to_sell, ordered, shares_left)
        month = PlanMonth(
            month=k,
            kind=PlanMonthKind.CURRENT if k == current else PlanMonthKind.FUTURE,
            withdrawn=withdrawn_now,
            amount=amount,
            still_to_sell=state.still_to_sell,
            sales=allocation.sales,
            skipped=allocation.skipped,
            nothing_to_sell=_nothing_reason(state, label, allocation),
        )
        months.append(month)
        remaining = _clamp_zero(remaining - withdrawn_now - month.planned_proceeds)
    return Plan(inputs.today, inputs.target, score, label, multiplier, tuple(months))

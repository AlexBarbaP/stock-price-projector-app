"""The pure planning function `plan_withdrawals` and its value types (spec 10, Grill Decisions
1-4 and 6-9).

No I/O, no clock, no other module: the use case passes today's (Europe/Amsterdam) date, the
year's target and withdrawals, the holdings with today's valuations, the thresholds and the
scaling, and gets back the month-by-month Withdrawal plan for the calendar year.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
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


def _check_label(label: ValuationLabel | None, score: int | None) -> None:
    if (label is None) != (score is None):
        raise InvalidValueError("score and label come together")
    if score is not None and not -SCORE_LIMIT <= score <= SCORE_LIMIT:
        raise InvalidValueError("score must be within -100..100")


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
    label: ValuationLabel | None = None
    """The ETF's own label and score when the plan was made (None in a snapshot stored before
    spec 14)."""
    score: int | None = None
    previous_shares: Decimal | None = None
    """Previous shares: the latest earlier snapshot's count for this Symbol and month, only
    when it differs."""

    def __post_init__(self) -> None:
        if not _is_whole(self.shares) or self.shares <= 0:
            raise InvalidValueError("a Suggested sale is a whole number of shares > 0")
        if self.limit_price.amount <= 0 or not _has_cents_only(self.limit_price.amount):
            raise InvalidValueError("the limit price is > 0 and in whole cents")
        _check_label(self.label, self.score)
        if self.previous_shares is not None and (
            not _is_whole(self.previous_shares) or self.previous_shares == self.shares
        ):
            raise InvalidValueError("previous shares are whole and differ from the shares")

    @property
    def amount(self) -> Money:
        """Planned proceeds: shares x limit price, no fee estimate (Grill Decision 6)."""
        return self.limit_price * self.shares


@dataclass(frozen=True, slots=True)
class SkippedEtf:
    """An ETF with no Suggested sale and its Skip reason; label and score as the plan saw them
    (None without a valuation or in a snapshot stored before spec 14)."""

    symbol_id: SymbolId
    reason: SkipReason
    label: ValuationLabel | None = None
    score: int | None = None

    def __post_init__(self) -> None:
        _check_label(self.label, self.score)


@dataclass(frozen=True, slots=True)
class NotNeededEtf:
    """An eligible ETF the ETFs before it in the sale order made unnecessary this month."""

    symbol_id: SymbolId
    label: ValuationLabel
    score: int

    def __post_init__(self) -> None:
        _check_label(self.label, self.score)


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
    withdrawn_dividends: Money | None = None
    """The dividends counted in `withdrawn` (zero with the dividends flag off); None in a
    snapshot stored before spec 14."""
    portfolio_label: ValuationLabel | None = None
    """The month's own Portfolio label, multiplier and Base amount: today's for a current or
    future month, those of the latest earlier plan for a past one (None when unknown)."""
    multiplier: Decimal | None = None
    base_amount: Money | None = None
    still_to_withdraw_at_start: Money | None = None
    carried_in: Money | None = None
    not_needed: tuple[NotNeededEtf, ...] | None = None
    """None for a past month and in a snapshot stored before spec 14."""
    opening_amount: Money | None = None
    """The month's Opening amount: its amount in the first plan that made it the current month,
    kept by the later plans of the year; None for a future month and when unknown."""

    def __post_init__(self) -> None:
        _check_month(self.month)
        currency = self.withdrawn.currency
        _same_currency(currency, self.amount, self.still_to_sell, self.withdrawn_dividends)
        _same_currency(currency, self.base_amount, self.still_to_withdraw_at_start)
        _same_currency(currency, self.carried_in, self.opening_amount)
        _same_currency(currency, *(s.limit_price for s in self.sales))
        if self.withdrawn_dividends is not None and not (
            Money.zero(currency) <= self.withdrawn_dividends <= self.withdrawn
        ):
            raise InvalidValueError("0 <= counted dividends <= withdrawn")
        if (self.portfolio_label is None) != (self.multiplier is None):
            raise InvalidValueError("a month's Portfolio label and multiplier come together")
        if self.kind is PlanMonthKind.PAST:
            self._check_past()
        else:
            self._check_planned()

    def _check_past(self) -> None:
        planned = (
            self.amount,
            self.still_to_sell,
            self.nothing_to_sell,
            self.still_to_withdraw_at_start,
            self.carried_in,
            self.not_needed,
        )
        if any(x is not None for x in planned) or self.sales or self.skipped:
            raise InvalidValueError("a past month shows only what was withdrawn")

    def _check_planned(self) -> None:
        if self.amount is None or self.still_to_sell is None:
            raise InvalidValueError("a current or future month has an amount")
        if self.kind is PlanMonthKind.FUTURE and (
            self.withdrawn.amount != 0 or self.opening_amount is not None
        ):
            raise InvalidValueError("a future month has no withdrawal and no Opening amount")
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

    @property
    def not_covered(self) -> Money | None:
        """Not covered: still to sell minus planned proceeds; None for a past month."""
        return None if self.still_to_sell is None else self.shortfall

    @property
    def months_left(self) -> int | None:
        """This month and the later ones up to December; None for a past month."""
        return None if self.kind is PlanMonthKind.PAST else DECEMBER + 1 - self.month

    @property
    def withdrawn_sales(self) -> Money | None:
        """Net sale proceeds: withdrawn minus the counted dividends; None when unknown."""
        if self.withdrawn_dividends is None:
            return None
        return self.withdrawn - self.withdrawn_dividends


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
    def dividends_included(self) -> Money | None:
        """The dividends counted in Withdrawn so far; None when a month does not know them."""
        dividends = [m.withdrawn_dividends for m in self.months]
        if any(d is None for d in dividends):
            return None
        return _total((d for d in dividends if d is not None), self.target.currency)

    @property
    def past_months(self) -> int:
        """How many months of the year are past."""
        return self.today.month - 1

    @property
    def past_withdrawn_sales(self) -> Money | None:
        """The net sale proceeds of the past months; None when a past month does not know
        them."""
        return self._past_total(lambda m: m.withdrawn_sales)

    @property
    def past_withdrawn_dividends(self) -> Money | None:
        """The dividends counted in the past months; None when a past month does not know
        them."""
        return self._past_total(lambda m: m.withdrawn_dividends)

    def _past_total(self, part: Callable[[PlanMonth], Money | None]) -> Money | None:
        parts = [part(m) for m in self.months[: self.past_months]]
        if any(p is None for p in parts):
            return None
        return _total((p for p in parts if p is not None), self.target.currency)

    @property
    def still_planned(self) -> Money:
        """The planned proceeds of the current and later months."""
        return _total((m.planned_proceeds for m in self.months), self.target.currency)

    @property
    def projected_year_end(self) -> Money:
        """Withdrawn so far plus the planned proceeds of the current and later months."""
        return self.withdrawn_so_far + self.still_planned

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
    not_needed: tuple[NotNeededEtf, ...]

    @property
    def eligible(self) -> int:
        return len(self.sales) + len(self.not_needed)


def _allocate(
    still_to_sell: Money, ordered: list[PlanHolding], shares_left: dict[SymbolId, Decimal]
) -> _Allocation:
    """Split the amount over the eligible ETFs in order: whole shares at the limit price, the
    euro remainder to the next ETF. Updates `shares_left` with the planned shares. An eligible
    ETF that gets no share is Not needed."""
    sales: list[SuggestedSale] = []
    skipped: list[SkippedEtf] = []
    not_needed: list[NotNeededEtf] = []
    remaining = still_to_sell
    for holding in ordered:
        reason = _skip_reason(holding, shares_left[holding.symbol_id])
        if reason is not None:
            skipped.append(SkippedEtf(holding.symbol_id, reason, holding.label, holding.score))
            continue
        limit, label, score = holding.limit_price, holding.label, holding.score
        if limit is None or label is None or score is None:  # pragma: no cover - skipped above
            continue
        affordable = (remaining.amount / limit.amount).to_integral_value(rounding=ROUND_FLOOR)
        shares = min(affordable, shares_left[holding.symbol_id])
        if shares > 0:
            sale = SuggestedSale(holding.symbol_id, shares, limit, label, score)
            sales.append(sale)
            shares_left[holding.symbol_id] -= shares
            remaining -= sale.amount
        else:
            not_needed.append(NotNeededEtf(holding.symbol_id, label, score))
    return _Allocation(tuple(sales), tuple(skipped), tuple(not_needed))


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


def _base(remaining: Money, months_left: int) -> Money:
    """Base amount: `round_money(R / n)`."""
    return Money(round_money(remaining.amount / months_left), remaining.currency)


def _counted_dividends(inputs: PlanInputs) -> Mapping[int, Money]:
    zero = Money.zero(inputs.target.currency)
    counted = {
        w.month: w.dividends
        for w in inputs.withdrawn
        if inputs.dividends_count and w.dividends is not None
    }
    return {month: counted.get(month, zero) for month in range(1, DECEMBER + 1)}


def _same_month_of(previous: Plan | None, year: int, month: int) -> PlanMonth | None:
    if previous is None or previous.year != year:
        return None
    return previous.months[month - 1]


def _past_month(k: int, withdrawn: Money, dividends: Money, earlier: PlanMonth | None) -> PlanMonth:
    """A past month keeps the label, multiplier and Base amount of the latest earlier plan."""
    return PlanMonth(
        k,
        PlanMonthKind.PAST,
        withdrawn,
        withdrawn_dividends=dividends,
        portfolio_label=None if earlier is None else earlier.portfolio_label,
        multiplier=None if earlier is None else earlier.multiplier,
        base_amount=None if earlier is None else earlier.base_amount,
        opening_amount=None if earlier is None else earlier.opening_amount,
    )


def _with_previous_shares(
    sales: tuple[SuggestedSale, ...], earlier: PlanMonth | None
) -> tuple[SuggestedSale, ...]:
    if earlier is None:
        return sales
    before = {s.symbol_id: s.shares for s in earlier.sales}
    return tuple(
        replace(s, previous_shares=before[s.symbol_id])
        if before.get(s.symbol_id, s.shares) != s.shares
        else s
        for s in sales
    )


def _opening_amount(amount: Money, earlier: PlanMonth | None) -> Money:
    """The current month's Opening amount: the one an earlier plan of the month gave it, else
    today's amount."""
    if earlier is None or earlier.opening_amount is None:
        return amount
    return earlier.opening_amount


def _unsold(meant: Money | None, month: PlanMonth) -> Money:
    """What a month meant to take and neither withdrew nor plans to: Carried in for the next
    month (zero when unknown)."""
    if meant is None:
        return Money.zero(month.withdrawn.currency)
    return _clamp_zero(meant - month.withdrawn - month.planned_proceeds)


def _capped(carried_in: Money, still_to_withdraw: Money) -> Money:
    """Carried in never exceeds what is still to withdraw: a target or multiplier lowered during
    the month leaves an Opening amount above what is left, and that gap was removed on purpose."""
    return min(carried_in, still_to_withdraw, key=lambda m: m.amount)


def plan_withdrawals(inputs: PlanInputs, previous: Plan | None = None) -> Plan:
    """The Withdrawal plan for `inputs.today`'s year (Grill Decision 8).

    `R = max(0, target - withdrawn before this month)`; each month from the current one to
    December gets `round_money(min(R x multiplier / n, R))` with `n` months left; the current
    month sells only what exceeds what is already withdrawn in it. The amount is split over the
    eligible ETFs by score; then `R` drops by the month's withdrawals and planned proceeds, so a
    shortfall spreads over the months left and nothing is carried past December.

    `previous`, the year's latest earlier plan, gives past months their label, multiplier and
    Base amount and each Suggested sale its Previous shares; it never changes an amount.
    """
    current = inputs.today.month
    year = inputs.today.year
    withdrawn = _withdrawn_by_month(inputs)
    dividends = _counted_dividends(inputs)
    score = _portfolio_score(inputs.holdings)
    label = inputs.thresholds.classify(score) if score is not None else None
    multiplier = inputs.scaling.multiplier(label) if label is not None else None
    ordered = _sale_order(inputs.holdings)
    shares_left = {h.symbol_id: h.whole_shares for h in inputs.holdings}

    months = [
        _past_month(k, withdrawn[k], dividends[k], _same_month_of(previous, year, k))
        for k in range(1, current)
    ]
    withdrawn_before = _total((m.withdrawn for m in months), inputs.target.currency)
    remaining = _clamp_zero(inputs.target - withdrawn_before)
    carried_in = (
        _capped(_unsold(months[-1].opening_amount, months[-1]), remaining)
        if months
        else Money.zero(inputs.target.currency)
    )
    for k in range(current, DECEMBER + 1):
        withdrawn_now = withdrawn[k]
        base = _base(remaining, DECEMBER + 1 - k)
        amount = _month_amount(remaining, multiplier, DECEMBER + 1 - k)
        state = _MonthState(remaining, amount, _clamp_zero(amount - withdrawn_now), multiplier)
        allocation = _allocate(state.still_to_sell, ordered, shares_left)
        earlier = _same_month_of(previous, year, k)
        opening = _opening_amount(amount, earlier) if k == current else None
        month = PlanMonth(
            month=k,
            kind=PlanMonthKind.CURRENT if k == current else PlanMonthKind.FUTURE,
            withdrawn=withdrawn_now,
            amount=amount,
            still_to_sell=state.still_to_sell,
            sales=_with_previous_shares(allocation.sales, earlier),
            skipped=allocation.skipped,
            nothing_to_sell=_nothing_reason(state, label, allocation),
            withdrawn_dividends=dividends[k],
            portfolio_label=label,
            multiplier=multiplier,
            base_amount=base,
            still_to_withdraw_at_start=remaining,
            carried_in=carried_in,
            not_needed=allocation.not_needed,
            opening_amount=opening,
        )
        months.append(month)
        remaining = _clamp_zero(remaining - withdrawn_now - month.planned_proceeds)
        carried_in = _capped(_unsold(amount if opening is None else opening, month), remaining)
    return Plan(inputs.today, inputs.target, score, label, multiplier, tuple(months))

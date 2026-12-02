"""HTTP adapter of the withdrawal module: the Withdrawal year, the Withdrawal settings, the
current Withdrawal plan and its history."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, ConfigDict, Field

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
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money, round_price, round_quantity
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.adapters.inbound.baseline_http import router as baseline_router
from app.withdrawal.adapters.inbound.next_year_http import router as next_year_router
from app.withdrawal.adapters.inbound.wiring import build_recalculate
from app.withdrawal.adapters.outbound.best_effort import SavepointScope
from app.withdrawal.adapters.outbound.database import SCHEMA
from app.withdrawal.adapters.outbound.plan_snapshots import SqlPlanSnapshotRepository
from app.withdrawal.adapters.outbound.portfolio_reader import PortfolioApiReader
from app.withdrawal.adapters.outbound.sale_recorder import PortfolioApiSaleRecorder
from app.withdrawal.adapters.outbound.stores import (
    SqlWithdrawalSettingsRepository,
    SqlWithdrawalYearRepository,
)
from app.withdrawal.application.errors import (
    InvalidCursorError,
    PlanSnapshotNotFoundError,
    SaleRefusal,
    SaleRefusedError,
)
from app.withdrawal.application.get_current_plan import CurrentPlan, GetCurrentPlan, PlanStatus
from app.withdrawal.application.get_plan_history import (
    GetPlanHistory,
    GetPlanSnapshot,
    PlanHistoryEntry,
)
from app.withdrawal.application.get_withdrawal_settings import (
    GetWithdrawalSettings,
    WithdrawalSettingsView,
)
from app.withdrawal.application.get_withdrawal_year import GetWithdrawalYear, WithdrawalYearView
from app.withdrawal.application.list_selectable_years import ListSelectableYears
from app.withdrawal.application.ports.outbound.portfolio_reader import RecordedSaleView
from app.withdrawal.application.ports.outbound.sale_recorder import SaleToRecord
from app.withdrawal.application.recalculate_plan import RecalculatePlan
from app.withdrawal.application.record_sale import RecordSale
from app.withdrawal.application.reset_valuation_scaling import (
    ResetValuationScaling,
    default_scaling,
)
from app.withdrawal.application.set_valuation_scaling import SetValuationScaling
from app.withdrawal.application.set_yearly_target import SetYearlyTarget
from app.withdrawal.domain.plan import (
    NothingToSellReason,
    PlanMonth,
    PlanMonthKind,
    SkipReason,
    SuggestedSale,
)
from app.withdrawal.domain.plan_change import PlanChange
from app.withdrawal.domain.plan_snapshot import PlanTrigger
from app.withdrawal.domain.portfolio_label import (
    MULTIPLIER_DP,
    MULTIPLIER_MAX,
    ScalingEffect,
    ScalingEffectKind,
    ValuationLabel,
)
from app.withdrawal.domain.withdrawal_year import MAX_YEAR, MIN_YEAR

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/withdrawal", tags=["withdrawal"])
router.include_router(baseline_router)
router.include_router(next_year_router)

type YearPath = Annotated[int, Path(ge=MIN_YEAR, le=MAX_YEAR)]
type Multiplier = Annotated[
    Decimal, Field(ge=0, le=MULTIPLIER_MAX, decimal_places=MULTIPLIER_DP, allow_inf_nan=False)
]


class WithdrawalYearRequest(BaseModel):
    target: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
    """Yearly target in EUR."""
    dividends_count: bool = True
    """Whether dividends received in the year count as withdrawn."""


class WithdrawalYearResponse(BaseModel):
    year: int
    target: Decimal | None
    """Null while no target is set for the year."""
    dividends_count: bool
    previous_target: Decimal | None
    """The previous year's target, read-only, to prefill the form."""

    @classmethod
    def of(cls, view: WithdrawalYearView) -> WithdrawalYearResponse:
        return cls(
            year=view.year,
            target=view.target,
            dividends_count=view.dividends_count,
            previous_target=view.previous_target,
        )


class ScalingBody(BaseModel):
    """Multiplier of the month's base amount by portfolio label, 0 to 3 with 2 decimals."""

    overpriced: Multiplier
    on_price: Multiplier
    underpriced: Multiplier


class WithdrawalSettingsBody(BaseModel):
    scaling: ScalingBody


class ScalingEffectBody(BaseModel):
    """What a multiplier does to the month's base amount: sell `percent` more or less than it,
    exactly it (`base`, percent 0) or nothing (`never`, percent 100)."""

    kind: ScalingEffectKind
    percent: int


class ScalingEffectsBody(BaseModel):
    overpriced: ScalingEffectBody
    on_price: ScalingEffectBody
    underpriced: ScalingEffectBody


class WithdrawalSettingsResponse(WithdrawalSettingsBody):
    effects: ScalingEffectsBody
    """The Scaling effect of each stored multiplier."""


class SelectableYearsResponse(BaseModel):
    current: int
    """This year by the owner's Amsterdam date."""
    years: list[int]
    """The Withdrawal years the Settings form offers: this year, then next year."""


class PlanSummary(BaseModel):
    """EUR, 2 dp."""

    target: Decimal
    withdrawn_so_far: Decimal
    projected_year_end: Decimal
    shortfall: Decimal
    """Target minus projected year-end, never below 0; not carried into the next year."""
    progress: Decimal | None
    """Withdrawn so far / target, 4 dp, capped at 1; null when the target is 0."""
    dividends_included: Decimal | None = None
    """The dividends counted in `withdrawn_so_far` (0 with the dividends flag off); null for a
    plan stored before these fields."""
    still_planned: Decimal = Decimal(0)
    """Planned proceeds of the current and later months."""
    planned_progress: Decimal | None = None
    """Still planned / target, 4 dp, capped at 1; null when the target is 0."""
    projected_progress: Decimal | None = None
    """Projected year-end / target, 4 dp, capped at 1; null when the target is 0."""
    past_months: int = 0
    """How many months of the year are past (0 in January)."""
    past_withdrawn_sales: Decimal | None = None
    """Net sale proceeds of the past months together; null when a past month does not know
    them (a plan stored before these fields)."""
    past_withdrawn_dividends: Decimal | None = None
    """Dividends counted in the past months together (0 with the dividends flag off); null like
    `past_withdrawn_sales`."""


class SuggestedSaleResponse(BaseModel):
    symbol_id: UUID
    shares: Decimal
    """Whole shares."""
    limit_price: Decimal
    """The 1-month high target rounded down to the cent, EUR."""
    amount: Decimal
    """Shares x limit price, EUR."""
    label: ValuationLabel | None = None
    """The ETF's label and score in the plan snapshot; null for a plan stored before them."""
    score: int | None = None
    previous_shares: Decimal | None = None
    """The share count the previous plan suggested for this ETF and month, when it differs."""

    @classmethod
    def of(cls, s: SuggestedSale) -> SuggestedSaleResponse:
        return cls(
            symbol_id=s.symbol_id.value,
            shares=s.shares,
            limit_price=_eur(s.limit_price),
            amount=_eur(s.amount),
            label=s.label,
            score=s.score,
            previous_shares=s.previous_shares,
        )


class SkippedEtfResponse(BaseModel):
    symbol_id: UUID
    reason: SkipReason
    label: ValuationLabel | None = None
    """The ETF's label and score in the plan snapshot; null without a valuation or for a plan
    stored before them."""
    score: int | None = None


class NotNeededEtfResponse(BaseModel):
    """An eligible ETF the ETFs before it made unnecessary this month."""

    symbol_id: UUID
    label: ValuationLabel
    score: int


class RecordedSaleResponse(BaseModel):
    """A sell recorded in the portfolio in this month (EUR)."""

    transaction_id: UUID
    symbol_id: UUID
    trade_date: date
    shares: Decimal
    fill_price: Decimal
    """Price per share of the sell, 4 dp."""
    net_proceeds: Decimal
    """Shares x fill price - fees, 2 dp."""

    @classmethod
    def of(cls, s: RecordedSaleView) -> RecordedSaleResponse:
        return cls(
            transaction_id=s.transaction_id,
            symbol_id=s.symbol_id.value,
            trade_date=s.trade_date,
            shares=round_quantity(s.shares),
            fill_price=round_price(s.fill_price),
            net_proceeds=round_money(s.net_proceeds),
        )


class PlanMonthResponse(BaseModel):
    """A past month shows what was withdrawn and keeps the label, multiplier and base amount of
    the plan it was last planned in; the current and later months the plan for it. The stored
    fields marked "null on a past month" (`still_to_withdraw_at_start`, `carried_in`,
    `not_needed`) are also null for a plan stored before them; the derived `months_left` and
    `not_covered` are not."""

    month: int
    kind: PlanMonthKind
    withdrawn: Decimal
    amount: Decimal | None
    still_to_sell: Decimal | None
    planned_proceeds: Decimal
    sales: list[SuggestedSaleResponse]
    skipped: list[SkippedEtfResponse]
    nothing_to_sell: NothingToSellReason | None
    withdrawn_sales: Decimal | None = None
    """Net sale proceeds in `withdrawn`."""
    withdrawn_dividends: Decimal | None = None
    """Dividends counted in `withdrawn` (0 with the dividends flag off)."""
    portfolio_label: ValuationLabel | None = None
    """The month's own Portfolio label and multiplier (null when unknown)."""
    multiplier: Decimal | None = None
    base_amount: Decimal | None = None
    """Still to withdraw at the start / months left, before scaling (null when unknown)."""
    still_to_withdraw_at_start: Decimal | None = None
    """Null on a past month."""
    months_left: int | None = None
    """This month and the later ones up to December; null on a past month."""
    carried_in: Decimal | None = None
    """What the previous month meant to take (its amount, or for the current or a past month its
    amount when it first became the current month) and neither withdrew nor plans to sell; above 0
    it is a shortfall spread into this month. Null on a past month."""
    not_covered: Decimal | None = None
    """Still to sell minus planned proceeds (whole shares); null on a past month."""
    not_needed: list[NotNeededEtfResponse] | None = None
    """Eligible ETFs with no sale this month; null on a past month."""
    recorded: list[RecordedSaleResponse] = []
    """The sells recorded in the portfolio in this month, by trade date."""

    @classmethod
    def of(cls, m: PlanMonth, recorded: Sequence[RecordedSaleView] = ()) -> PlanMonthResponse:
        return cls(
            month=m.month,
            kind=m.kind,
            withdrawn=_eur(m.withdrawn),
            amount=_eur_or_none(m.amount),
            still_to_sell=_eur_or_none(m.still_to_sell),
            planned_proceeds=_eur(m.planned_proceeds),
            sales=[SuggestedSaleResponse.of(s) for s in m.sales],
            skipped=[
                SkippedEtfResponse(
                    symbol_id=k.symbol_id.value, reason=k.reason, label=k.label, score=k.score
                )
                for k in m.skipped
            ],
            nothing_to_sell=m.nothing_to_sell,
            withdrawn_sales=_eur_or_none(m.withdrawn_sales),
            withdrawn_dividends=_eur_or_none(m.withdrawn_dividends),
            portfolio_label=m.portfolio_label,
            multiplier=None if m.multiplier is None else _shown(m.multiplier),
            base_amount=_eur_or_none(m.base_amount),
            still_to_withdraw_at_start=_eur_or_none(m.still_to_withdraw_at_start),
            months_left=m.months_left,
            carried_in=_eur_or_none(m.carried_in),
            not_covered=_eur_or_none(m.not_covered),
            not_needed=None
            if m.not_needed is None
            else [
                NotNeededEtfResponse(symbol_id=n.symbol_id.value, label=n.label, score=n.score)
                for n in m.not_needed
            ],
            recorded=[RecordedSaleResponse.of(r) for r in recorded],
        )


class PlanResponse(BaseModel):
    """With `status` `no-target` only `year` and `status` are set and `months` is empty."""

    status: Literal["ok", "no-target"]
    year: int
    snapshot_id: UUID | None = None
    created_at: datetime | None = None
    trigger: PlanTrigger | None = None
    plan_month: str | None = None
    """`YYYY-MM`: the current month when the plan was made."""
    summary: PlanSummary | None = None
    portfolio_score: int | None = None
    portfolio_label: ValuationLabel | None = None
    """Null when no held ETF has a score and a value (`no-valuation`)."""
    multiplier: Decimal | None = None
    prices_as_of: datetime | None = None
    """The oldest price among the held ETFs when the plan was made; null when none had one or
    for a plan stored before this field."""
    prices_stale: bool | None = None
    """True when a trading day's close is missing since `prices_as_of`; null without it."""
    months: list[PlanMonthResponse] = []

    @classmethod
    def of(cls, current: CurrentPlan) -> PlanResponse:
        snapshot = current.snapshot
        if snapshot is None:
            return cls(status=current.status.value, year=current.year)
        plan = snapshot.plan
        return cls(
            status="ok",
            year=current.year,
            snapshot_id=snapshot.snapshot_id,
            created_at=snapshot.created_at,
            trigger=snapshot.trigger,
            plan_month=snapshot.plan_month,
            summary=PlanSummary(
                target=_eur(plan.target),
                withdrawn_so_far=_eur(plan.withdrawn_so_far),
                projected_year_end=_eur(plan.projected_year_end),
                shortfall=_eur(plan.shortfall),
                progress=current.progress,
                dividends_included=_eur_or_none(plan.dividends_included),
                still_planned=_eur(plan.still_planned),
                planned_progress=current.planned_progress,
                projected_progress=current.projected_progress,
                past_months=plan.past_months,
                past_withdrawn_sales=_eur_or_none(plan.past_withdrawn_sales),
                past_withdrawn_dividends=_eur_or_none(plan.past_withdrawn_dividends),
            ),
            portfolio_score=plan.portfolio_score,
            portfolio_label=plan.portfolio_label,
            multiplier=None if plan.multiplier is None else _shown(plan.multiplier),
            prices_as_of=snapshot.prices_as_of,
            prices_stale=current.prices_stale,
            months=[PlanMonthResponse.of(m, current.recorded_in(m.month)) for m in plan.months],
        )


class RecordSaleResponse(PlanResponse):
    """The plan as `GET /plan` returns it. `plan_pending` is true when the sale is recorded but
    the plan could not be recalculated yet: `status` and the rest are then the latest stored plan
    (`ok` with no months when none is stored yet, `no-target` only without a target) and the plan
    updates shortly."""

    plan_pending: bool = False


class OversellProblem(ProblemDetails):
    """A sale that would take the Symbol's shares below zero on `trade_date`; the same fields as
    the portfolio's `negative-holding` problem."""

    held: str
    requested: str
    trade_date: str


class RecordSaleRequest(BaseModel):
    """A sell as entered: price per share and fees in euro."""

    model_config = ConfigDict(extra="forbid")

    symbol_id: UUID
    trade_date: date
    quantity: Annotated[Decimal, Field(gt=0, max_digits=12)]
    price: Annotated[Decimal, Field(gt=0, max_digits=12)]
    fees: Annotated[Decimal, Field(ge=0, max_digits=12)] = Decimal(0)


class TriggeringSaleResponse(BaseModel):
    """The sale a `sale-recorded` snapshot was made for, as entered: price per share, EUR."""

    symbol_id: UUID
    shares: Decimal
    price: Decimal


class LimitPriceResponse(BaseModel):
    symbol_id: UUID
    limit_price: Decimal
    """EUR."""


class ShareChangeResponse(BaseModel):
    """A Symbol and month whose suggested shares differ from the previous snapshot's (0: no
    sale)."""

    month: int
    symbol_id: UUID
    previous_shares: Decimal
    shares: Decimal


class PlanChangeResponse(BaseModel):
    """What the snapshot changed against the year's previous one. The `previous_*` fields are
    null for the year's first snapshot (and `previous_portfolio_label` and `previous_multiplier`
    also when the previous plan had no label)."""

    sale: TriggeringSaleResponse | None
    """Set on a `sale-recorded` snapshot stored since spec 14; null otherwise."""
    previous_target: Decimal | None
    previous_portfolio_label: ValuationLabel | None
    previous_multiplier: Decimal | None
    limit_prices: list[LimitPriceResponse]
    """The current month's Suggested sales, in sale order."""
    still_to_sell: Decimal | None
    """What the current month still has to sell, EUR."""
    share_changes: list[ShareChangeResponse]
    """Over the current and later months, month by month."""
    suggestion_unchanged: bool
    """The current month suggests the same ETFs with the same shares as before; false for the
    year's first snapshot."""

    @classmethod
    def of(cls, c: PlanChange) -> PlanChangeResponse:
        sale = c.sale
        return cls(
            sale=None
            if sale is None
            else TriggeringSaleResponse(
                symbol_id=sale.symbol_id.value,
                shares=round_quantity(sale.shares),
                price=round_price(sale.price.amount),
            ),
            previous_target=None if c.previous_target is None else _eur(c.previous_target),
            previous_portfolio_label=c.previous_portfolio_label,
            previous_multiplier=None
            if c.previous_multiplier is None
            else _shown(c.previous_multiplier),
            limit_prices=[
                LimitPriceResponse(symbol_id=s.symbol_id.value, limit_price=_eur(s.limit_price))
                for s in c.current_month_sales
            ],
            still_to_sell=_eur_or_none(c.still_to_sell),
            share_changes=[
                ShareChangeResponse(
                    month=x.month,
                    symbol_id=x.symbol_id.value,
                    previous_shares=x.previous_shares,
                    shares=x.shares,
                )
                for x in c.share_changes
            ],
            suggestion_unchanged=c.suggestion_unchanged,
        )


class PlanHistoryItem(BaseModel):
    snapshot_id: UUID
    created_at: datetime
    trigger: PlanTrigger
    plan_month: str
    target: Decimal
    withdrawn_so_far: Decimal
    projected_year_end: Decimal
    portfolio_label: ValuationLabel | None
    multiplier: Decimal | None
    detail: PlanChangeResponse
    """What this snapshot changed against the year's previous one."""

    @classmethod
    def of(cls, entry: PlanHistoryEntry) -> PlanHistoryItem:
        snapshot = entry.snapshot
        plan = snapshot.plan
        return cls(
            snapshot_id=snapshot.snapshot_id,
            created_at=snapshot.created_at,
            trigger=snapshot.trigger,
            plan_month=snapshot.plan_month,
            target=_eur(plan.target),
            withdrawn_so_far=_eur(plan.withdrawn_so_far),
            projected_year_end=_eur(plan.projected_year_end),
            portfolio_label=plan.portfolio_label,
            multiplier=plan.multiplier,
            detail=PlanChangeResponse.of(entry.change),
        )


class PlanSnapshotResponse(PlanResponse):
    """One stored Plan snapshot as `GET /plan` shows a plan, with its Plan change. A past
    snapshot is shown as it was made: `recorded` is empty and `prices_stale` is null."""

    detail: PlanChangeResponse

    @classmethod
    def of_entry(cls, entry: PlanHistoryEntry) -> PlanSnapshotResponse:
        snapshot = entry.snapshot
        plan = PlanResponse.of(CurrentPlan(snapshot.year, PlanStatus.OK, snapshot))
        return cls(**plan.model_dump(), detail=PlanChangeResponse.of(entry.change))


def _eur(money: Money) -> Decimal:
    return round_money(money.amount)


def _eur_or_none(money: Money | None) -> Decimal | None:
    return None if money is None else _eur(money)


_MULTIPLIER_STEP = Decimal(1).scaleb(-MULTIPLIER_DP)


def _shown(multiplier: Decimal) -> Decimal:
    """A multiplier (not money) with always two decimals, so a write and the read after it
    look the same."""
    return multiplier.quantize(_MULTIPLIER_STEP, rounding=ROUND_HALF_EVEN)


def _effect(multiplier: Decimal) -> ScalingEffectBody:
    effect = ScalingEffect.of(multiplier)
    return ScalingEffectBody(kind=effect.kind, percent=effect.percent)


def _settings_body(settings: WithdrawalSettingsView) -> WithdrawalSettingsResponse:
    return WithdrawalSettingsResponse(
        scaling=ScalingBody(
            overpriced=_shown(settings.overpriced),
            on_price=_shown(settings.on_price),
            underpriced=_shown(settings.underpriced),
        ),
        effects=ScalingEffectsBody(
            overpriced=_effect(settings.overpriced),
            on_price=_effect(settings.on_price),
            underpriced=_effect(settings.underpriced),
        ),
    )


def _unprocessable(error: InvalidValueError, field: str) -> ProblemError:
    return ProblemError(
        422,
        "Request validation failed.",
        errors=[{"loc": ["body", field], "msg": str(error), "type": "value_error"}],
    )


def _get_year(session: DbSession) -> GetWithdrawalYear:
    return GetWithdrawalYear(SqlWithdrawalYearRepository(session))


def _publisher(request: Request, session: DbSession) -> OutboxEventPublisher:
    return OutboxEventPublisher(session, SCHEMA, request.app.state.dispatcher.wake)


def _set_target(
    request: Request,
    session: DbSession,
    events: Annotated[OutboxEventPublisher, Depends(_publisher)],
) -> SetYearlyTarget:
    state = request.app.state
    return SetYearlyTarget(SqlWithdrawalYearRepository(session), events, state.clock, state.ids)


def _get_settings(session: DbSession) -> GetWithdrawalSettings:
    return GetWithdrawalSettings(SqlWithdrawalSettingsRepository(session))


def _set_scaling(
    request: Request,
    session: DbSession,
    events: Annotated[OutboxEventPublisher, Depends(_publisher)],
) -> SetValuationScaling:
    state = request.app.state
    return SetValuationScaling(
        SqlWithdrawalSettingsRepository(session), events, state.clock, state.ids
    )


def _reset_scaling(
    request: Request,
    session: DbSession,
    events: Annotated[OutboxEventPublisher, Depends(_publisher)],
) -> ResetValuationScaling:
    state = request.app.state
    return ResetValuationScaling(
        SqlWithdrawalSettingsRepository(session), events, state.clock, state.ids
    )


def _recalculate(request: Request, session: DbSession) -> RecalculatePlan:
    state = request.app.state
    return build_recalculate(
        session,
        state.portfolio_api,
        state.valuation_api,
        state.clock,
        state.ids,
        state.dispatcher.wake,
    )


def _current_plan(
    request: Request,
    session: DbSession,
    recalculate: Annotated[RecalculatePlan, Depends(_recalculate)],
) -> GetCurrentPlan:
    return GetCurrentPlan(
        SqlWithdrawalYearRepository(session),
        SqlPlanSnapshotRepository(session),
        recalculate,
        PortfolioApiReader(request.app.state.portfolio_api),
        request.app.state.clock,
    )


def _record_sale(
    request: Request,
    session: DbSession,
    recalculate: Annotated[RecalculatePlan, Depends(_recalculate)],
    current: Annotated[GetCurrentPlan, Depends(_current_plan)],
) -> RecordSale:
    state = request.app.state
    return RecordSale(
        PortfolioApiSaleRecorder(state.portfolio_api),
        recalculate,
        current,
        SqlPlanSnapshotRepository(session),
        SqlWithdrawalYearRepository(session),
        state.clock,
        SavepointScope(session),
    )


def _sale_problem(e: SaleRefusedError) -> ProblemError:
    match e.kind:
        case SaleRefusal.OVERSELL if e.oversell is not None:
            oversell = e.oversell
            return ProblemError(
                422,
                str(e),
                type="negative-holding",
                held=str(round_quantity(oversell.held)),
                requested=str(round_quantity(oversell.requested)),
                trade_date=oversell.trade_date.isoformat(),
            )
        case SaleRefusal.CONFLICT:
            return ProblemError(409, str(e))
        case SaleRefusal.UNKNOWN_SYMBOL:
            return validation_problem(e.field, str(e), "symbol_not_tracked")
        case SaleRefusal.INVALID | SaleRefusal.OVERSELL:
            return validation_problem(e.field, str(e), "invalid_transaction")


def _plan_history(request: Request, session: DbSession) -> GetPlanHistory:
    return GetPlanHistory(SqlPlanSnapshotRepository(session), request.app.state.clock)


def _plan_snapshot(session: DbSession) -> GetPlanSnapshot:
    return GetPlanSnapshot(SqlPlanSnapshotRepository(session))


def _selectable_years(request: Request) -> ListSelectableYears:
    return ListSelectableYears(request.app.state.clock)


@router.get("/years")
async def list_withdrawal_years(
    query: Annotated[ListSelectableYears, Depends(_selectable_years)],
) -> SelectableYearsResponse:
    """The Selectable years: this year and next year by the owner's Amsterdam date."""
    years = query()
    return SelectableYearsResponse(current=years.current, years=list(years.years))


@router.get("/years/{year}", responses={422: {"model": ValidationProblem}})
async def get_withdrawal_year(
    year: YearPath, query: Annotated[GetWithdrawalYear, Depends(_get_year)]
) -> WithdrawalYearResponse:
    """An unset year answers 200 with a null target."""
    return WithdrawalYearResponse.of(await query(year))


@router.put("/years/{year}", responses={422: {"model": ValidationProblem}})
async def put_withdrawal_year(
    year: YearPath,
    body: WithdrawalYearRequest,
    command: Annotated[SetYearlyTarget, Depends(_set_target)],
    query: Annotated[GetWithdrawalYear, Depends(_get_year)],
) -> WithdrawalYearResponse:
    """Saving the current year's target recalculates its plan soon after, from the
    `YearlyTargetSet` event (trigger `target-changed`)."""
    try:
        await command(year=year, target=body.target, dividends_count=body.dividends_count)
    except InvalidValueError as e:
        raise _unprocessable(e, "target") from e
    return WithdrawalYearResponse.of(await query(year))


@router.get("/settings")
async def get_withdrawal_settings(
    query: Annotated[GetWithdrawalSettings, Depends(_get_settings)],
) -> WithdrawalSettingsResponse:
    return _settings_body(await query())


@router.put("/settings", responses={422: {"model": ValidationProblem}})
async def put_withdrawal_settings(
    body: WithdrawalSettingsBody,
    command: Annotated[SetValuationScaling, Depends(_set_scaling)],
    query: Annotated[GetWithdrawalSettings, Depends(_get_settings)],
) -> WithdrawalSettingsResponse:
    """Saving the multipliers recalculates the current year's plan soon after, from the
    `ValuationScalingSet` event (trigger `scaling-changed`)."""
    try:
        await command(**body.scaling.model_dump())
    except InvalidValueError as e:
        raise _unprocessable(e, "scaling") from e
    return _settings_body(await query())


@router.get("/settings/defaults")
async def get_default_withdrawal_settings() -> WithdrawalSettingsResponse:
    """The Scaling defaults the reset restores."""
    return _settings_body(default_scaling())


@router.post("/settings/reset")
async def reset_withdrawal_settings(
    command: Annotated[ResetValuationScaling, Depends(_reset_scaling)],
    query: Annotated[GetWithdrawalSettings, Depends(_get_settings)],
) -> WithdrawalSettingsResponse:
    """Restore the Scaling defaults; the plan recalculates soon after, from the
    `ValuationScalingSet` event (trigger `scaling-changed`). Already at the defaults: nothing
    changes."""
    await command()
    return _settings_body(await query())


@router.get("/plan")
async def get_withdrawal_plan(
    query: Annotated[GetCurrentPlan, Depends(_current_plan)],
) -> PlanResponse:
    """The current year's latest plan; computed and stored on the first view. Without a
    Yearly target: 200 with `status` `no-target`."""
    return PlanResponse.of(await query())


@router.get(
    "/plan/history",
    responses={422: {"model": ValidationProblem, "description": "Invalid cursor or limit"}},
)
async def list_withdrawal_plan_history(
    query: Annotated[GetPlanHistory, Depends(_plan_history)],
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    year: Annotated[int | None, Query(ge=MIN_YEAR, le=MAX_YEAR)] = None,
) -> CursorPage[PlanHistoryItem]:
    """A year's plan snapshots, latest first; `year` defaults to the current year."""
    try:
        page = await query(cursor=cursor, limit=limit, year=year)
    except InvalidCursorError as e:
        raise invalid_cursor_problem() from e
    return CursorPage[PlanHistoryItem](
        items=[PlanHistoryItem.of(e) for e in page.items], next_cursor=page.next_cursor
    )


@router.get(
    "/plan/history/{snapshot_id}",
    responses={
        404: {"model": ProblemDetails, "description": "No such Plan snapshot"},
        422: {"model": ValidationProblem, "description": "The id is not a UUID"},
    },
)
async def get_withdrawal_plan_snapshot(
    snapshot_id: UUID, query: Annotated[GetPlanSnapshot, Depends(_plan_snapshot)]
) -> PlanSnapshotResponse:
    """One Plan snapshot of any year as it was made, with what it changed against the year's
    previous one ("View snapshot")."""
    try:
        entry = await query(snapshot_id)
    except PlanSnapshotNotFoundError as e:
        raise ProblemError(404, "Plan snapshot not found.") from e
    return PlanSnapshotResponse.of_entry(entry)


@router.post(
    "/sales",
    status_code=201,
    responses={
        409: {"model": ProblemDetails, "description": "The ledger changed meanwhile"},
        422: {
            "model": OversellProblem | ValidationProblem,
            "description": "Invalid sale, untracked Symbol or a negative holding",
        },
    },
)
async def record_withdrawal_sale(
    body: RecordSaleRequest, command: Annotated[RecordSale, Depends(_record_sale)]
) -> RecordSaleResponse:
    """Records a sell in the portfolio, recalculates the plan and returns it as `GET /plan`
    does. An oversell is refused with the portfolio's own `negative-holding` problem. After the
    sale is recorded this never answers an error: if the plan cannot be recalculated, `plan_pending`
    is true."""
    try:
        recorded = await command(
            SaleToRecord(
                SymbolId(body.symbol_id), body.trade_date, body.quantity, body.price, body.fees
            )
        )
    except SaleRefusedError as e:
        raise _sale_problem(e) from e
    return RecordSaleResponse(
        **PlanResponse.of(recorded.plan).model_dump(), plan_pending=recorded.plan_pending
    )

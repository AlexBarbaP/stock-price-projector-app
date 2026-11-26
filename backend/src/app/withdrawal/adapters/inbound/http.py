"""HTTP adapter of the withdrawal module: the Withdrawal year, the Withdrawal settings, the
current Withdrawal plan and its history."""

from __future__ import annotations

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
from app.shared_kernel.rounding import round_money, round_quantity
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.adapters.inbound.wiring import build_recalculate
from app.withdrawal.adapters.outbound.database import SCHEMA
from app.withdrawal.adapters.outbound.plan_snapshots import SqlPlanSnapshotRepository
from app.withdrawal.adapters.outbound.sale_recorder import PortfolioApiSaleRecorder
from app.withdrawal.adapters.outbound.stores import (
    SqlWithdrawalSettingsRepository,
    SqlWithdrawalYearRepository,
)
from app.withdrawal.application.errors import InvalidCursorError, SaleRefusal, SaleRefusedError
from app.withdrawal.application.get_current_plan import CurrentPlan, GetCurrentPlan
from app.withdrawal.application.get_plan_history import GetPlanHistory
from app.withdrawal.application.get_withdrawal_settings import (
    GetWithdrawalSettings,
    WithdrawalSettingsView,
)
from app.withdrawal.application.get_withdrawal_year import GetWithdrawalYear, WithdrawalYearView
from app.withdrawal.application.ports.outbound.plan_snapshots import PlanSnapshotSummary
from app.withdrawal.application.ports.outbound.sale_recorder import SaleToRecord
from app.withdrawal.application.recalculate_plan import RecalculatePlan
from app.withdrawal.application.record_sale import RecordSale
from app.withdrawal.application.set_valuation_scaling import SetValuationScaling
from app.withdrawal.application.set_yearly_target import SetYearlyTarget
from app.withdrawal.domain.plan import (
    NothingToSellReason,
    PlanMonth,
    PlanMonthKind,
    SkipReason,
)
from app.withdrawal.domain.plan_snapshot import PlanTrigger
from app.withdrawal.domain.portfolio_label import MULTIPLIER_DP, MULTIPLIER_MAX, ValuationLabel
from app.withdrawal.domain.withdrawal_year import MAX_YEAR, MIN_YEAR

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/withdrawal", tags=["withdrawal"])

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


class PlanSummary(BaseModel):
    """EUR, 2 dp."""

    target: Decimal
    withdrawn_so_far: Decimal
    projected_year_end: Decimal
    shortfall: Decimal
    """Target minus projected year-end, never below 0; not carried into the next year."""
    progress: Decimal | None
    """Withdrawn so far / target, 4 dp, capped at 1; null when the target is 0."""


class SuggestedSaleResponse(BaseModel):
    symbol_id: UUID
    shares: Decimal
    """Whole shares."""
    limit_price: Decimal
    """The 1-month high target rounded down to the cent, EUR."""
    amount: Decimal
    """Shares x limit price, EUR."""


class SkippedEtfResponse(BaseModel):
    symbol_id: UUID
    reason: SkipReason


class PlanMonthResponse(BaseModel):
    """A past month shows only `withdrawn`; the current and later months the plan for it."""

    month: int
    kind: PlanMonthKind
    withdrawn: Decimal
    amount: Decimal | None
    still_to_sell: Decimal | None
    planned_proceeds: Decimal
    sales: list[SuggestedSaleResponse]
    skipped: list[SkippedEtfResponse]
    nothing_to_sell: NothingToSellReason | None

    @classmethod
    def of(cls, m: PlanMonth) -> PlanMonthResponse:
        return cls(
            month=m.month,
            kind=m.kind,
            withdrawn=_eur(m.withdrawn),
            amount=None if m.amount is None else _eur(m.amount),
            still_to_sell=None if m.still_to_sell is None else _eur(m.still_to_sell),
            planned_proceeds=_eur(m.planned_proceeds),
            sales=[
                SuggestedSaleResponse(
                    symbol_id=s.symbol_id.value,
                    shares=s.shares,
                    limit_price=_eur(s.limit_price),
                    amount=_eur(s.amount),
                )
                for s in m.sales
            ],
            skipped=[
                SkippedEtfResponse(symbol_id=k.symbol_id.value, reason=k.reason) for k in m.skipped
            ],
            nothing_to_sell=m.nothing_to_sell,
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
                progress=progress_of(plan.withdrawn_so_far, plan.target),
            ),
            portfolio_score=plan.portfolio_score,
            portfolio_label=plan.portfolio_label,
            multiplier=None if plan.multiplier is None else _shown(plan.multiplier),
            months=[PlanMonthResponse.of(m) for m in plan.months],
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

    @classmethod
    def of(cls, s: PlanSnapshotSummary) -> PlanHistoryItem:
        return cls(
            snapshot_id=s.snapshot_id,
            created_at=s.created_at,
            trigger=s.trigger,
            plan_month=s.plan_month,
            target=s.target,
            withdrawn_so_far=s.withdrawn_so_far,
            projected_year_end=s.projected_year_end,
            portfolio_label=None
            if s.portfolio_label is None
            else ValuationLabel(s.portfolio_label),
            multiplier=s.multiplier,
        )


def _eur(money: Money) -> Decimal:
    return round_money(money.amount)


_PROGRESS_STEP = Decimal("0.0001")


def progress_of(withdrawn: Money, target: Money) -> Decimal | None:
    """The share of the target already withdrawn, for the progress bar (0 to 1, 4 dp)."""
    if target.amount <= 0:
        return None
    ratio = min(max(withdrawn.amount, Decimal(0)) / target.amount, Decimal(1))
    return ratio.quantize(_PROGRESS_STEP, rounding=ROUND_HALF_EVEN)


_MULTIPLIER_STEP = Decimal(1).scaleb(-MULTIPLIER_DP)


def _shown(multiplier: Decimal) -> Decimal:
    """A multiplier (not money) with always two decimals, so a write and the read after it
    look the same."""
    return multiplier.quantize(_MULTIPLIER_STEP, rounding=ROUND_HALF_EVEN)


def _settings_body(settings: WithdrawalSettingsView) -> WithdrawalSettingsBody:
    return WithdrawalSettingsBody(
        scaling=ScalingBody(
            overpriced=_shown(settings.overpriced),
            on_price=_shown(settings.on_price),
            underpriced=_shown(settings.underpriced),
        )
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
        session.begin_nested,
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
) -> WithdrawalSettingsBody:
    return _settings_body(await query())


@router.put("/settings", responses={422: {"model": ValidationProblem}})
async def put_withdrawal_settings(
    body: WithdrawalSettingsBody,
    command: Annotated[SetValuationScaling, Depends(_set_scaling)],
    query: Annotated[GetWithdrawalSettings, Depends(_get_settings)],
) -> WithdrawalSettingsBody:
    """Saving the multipliers recalculates the current year's plan soon after, from the
    `ValuationScalingSet` event (trigger `scaling-changed`)."""
    try:
        await command(**body.scaling.model_dump())
    except InvalidValueError as e:
        raise _unprocessable(e, "scaling") from e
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
) -> CursorPage[PlanHistoryItem]:
    """The current year's plan snapshots, latest first."""
    try:
        page = await query(cursor=cursor, limit=limit)
    except InvalidCursorError as e:
        raise invalid_cursor_problem() from e
    return CursorPage[PlanHistoryItem](
        items=[PlanHistoryItem.of(s) for s in page.items], next_cursor=page.next_cursor
    )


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

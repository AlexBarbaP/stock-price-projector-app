"""HTTP adapter of the valuation module: the projection and the suggested period."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from app.platform.database import DbSession
from app.platform.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, CursorPage
from app.platform.problems import (
    ProblemDetails,
    ProblemError,
    ValidationProblem,
    invalid_cursor_problem,
)
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.inbound.settings_http import ThresholdsBody
from app.valuation.adapters.outbound.label_board_store import SqlLabelBoardReader
from app.valuation.adapters.outbound.marketdata_prices import MarketdataPriceSeries
from app.valuation.adapters.outbound.marketdata_symbols import MarketdataSymbolCatalog
from app.valuation.adapters.outbound.projection_cache_store import SqlProjectionCache
from app.valuation.adapters.outbound.settings_store import SqlValuationSettingsRepository
from app.valuation.application.errors import (
    InvalidCursorError,
    InvalidPeriodError,
    NoPricesError,
    SymbolNotFoundError,
)
from app.valuation.application.label_queries import ListLabels, NamedLabel
from app.valuation.application.project_symbol import ProjectSymbol, SuggestPeriod
from app.valuation.application.results import (
    AccuracyStatus,
    AccuracyView,
    Band,
    ConsensusProjection,
    ModelProjection,
    NoticeView,
    Projection,
    TargetsView,
    WarningView,
)
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.sell_window import SellWindow, WindowUnit
from app.valuation.domain.valuation import ValuationLabel

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/valuation", tags=["valuation"])


class WindowUnitParam(StrEnum):
    WEEKS = "weeks"
    MONTHS = "months"
    YEARS = "years"


_UNITS = {
    WindowUnitParam.WEEKS: WindowUnit.WEEKS,
    WindowUnitParam.MONTHS: WindowUnit.MONTHS,
    WindowUnitParam.YEARS: WindowUnit.YEARS,
}
_UNIT_PARAMS = {unit: param for param, unit in _UNITS.items()}


class SellWindowResponse(BaseModel):
    amount: int
    unit: WindowUnitParam


class TargetsResponse(BaseModel):
    """Low / fair / high price at the window end, in the Symbol's currency, 4 dp."""

    low: Decimal
    fair: Decimal
    high: Decimal

    @classmethod
    def of(cls, view: TargetsView | None) -> TargetsResponse | None:
        return None if view is None else cls(low=view.low, fair=view.fair, high=view.high)


class WarningResponse(BaseModel):
    kind: str
    have: int
    need: int
    text: str

    @classmethod
    def of(cls, view: WarningView) -> WarningResponse:
        return cls(kind=view.kind, have=view.have, need=view.need, text=view.text)


def _measured(view: AccuracyView | None) -> AccuracyView:
    """The endpoint always asks for accuracy (`include_accuracy` defaults to True), so every
    view carries one; None here is a programming error, not a request error."""
    if view is None:
        raise RuntimeError("the projection was made without the accuracy check")
    return view


class AccuracyResponse(BaseModel):
    """How the targets fared on past evaluation dates in the period, for the same window.

    `measured`: hit rate (0 to 1), signed median error and median absolute error (ratios,
    4 dp) over `samples` dates. `not_enough_history`: fewer than 20 dates; `samples` says how
    many. `not_applicable`: no targets for this window; `reason` says why."""

    status: AccuracyStatus
    hit_rate: Decimal | None
    """Share of evaluation dates on which the high target was reached within the window."""
    median_error: Decimal | None
    """Median of (close at window end - fair target) / fair target; negative: too high."""
    median_abs_error: Decimal | None
    samples: int | None
    min_samples: int
    """Evaluation dates needed before the result is measured (shows "13 of 20")."""
    reason: str | None

    @classmethod
    def of(cls, view: AccuracyView) -> AccuracyResponse:
        return cls(
            status=view.status,
            hit_rate=view.hit_rate,
            median_error=view.median_error,
            median_abs_error=view.median_abs_error,
            samples=view.samples,
            min_samples=view.min_samples,
            reason=view.reason,
        )


class ModelProjectionResponse(BaseModel):
    model: ModelId
    model_name: str
    targets: TargetsResponse | None
    """Null when the model gives no value; `no_value_reason` says why."""
    score: int | None
    """-100 (underpriced) to +100 (overpriced)."""
    no_value_reason: str | None
    warnings: list[WarningResponse]
    touch_probability: Decimal | None
    """Monte Carlo only: chance of touching the high target, 4 dp."""
    accuracy: AccuracyResponse
    label: ValuationLabel | None
    """The label of `score` under the stored thresholds; null without a score."""

    @classmethod
    def of(cls, view: ModelProjection) -> ModelProjectionResponse:
        return cls(
            model=view.model,
            model_name=view.model.display_name,
            targets=TargetsResponse.of(view.targets),
            score=view.score,
            no_value_reason=view.no_value_reason,
            warnings=[WarningResponse.of(w) for w in view.warnings],
            touch_probability=view.touch_probability,
            accuracy=AccuracyResponse.of(_measured(view.accuracy)),
            label=view.label,
        )


class ConsensusResponse(BaseModel):
    targets: TargetsResponse | None
    score: int | None
    models_used: list[ModelId]

    @classmethod
    def of(cls, view: ConsensusProjection) -> ConsensusResponse:
        return cls(
            targets=TargetsResponse.of(view.targets),
            score=view.score,
            models_used=list(view.models_used),
        )


class NoticeResponse(BaseModel):
    kind: str
    model: ModelId
    text: str

    @classmethod
    def of(cls, view: NoticeView) -> NoticeResponse:
        return cls(kind=view.kind, model=view.model, text=view.text)


class TargetSourceResponse(BaseModel):
    default_model: ModelId | None
    """Null when the target source is the consensus."""
    targets: TargetsResponse | None
    score: int | None
    label: ValuationLabel | None
    notices: list[NoticeResponse]
    accuracy: AccuracyResponse
    """The consensus's accuracy, or the default model's (the consensus's when its targets
    came from the consensus)."""
    high_vs_last_close: Decimal | None
    """`high / last close - 1`, 4 dp (0.0660 is +6,60%); null without targets."""
    summary: str
    """Where the targets and score come from: the weighting, models left out, or why a default
    model fell back to the consensus."""


class BandResponse(BaseModel):
    """Low / fair / high lines from the last price date (at the last close) to the window end."""

    model: ModelId | None
    """Null for the target source's band."""
    start_date: dt.date
    end_date: dt.date
    start_price: Decimal
    low: Decimal
    fair: Decimal
    high: Decimal

    @classmethod
    def of(cls, band: Band) -> BandResponse:
        return cls(
            model=band.model,
            start_date=band.start_date,
            end_date=band.end_date,
            start_price=band.start_price,
            low=band.low,
            fair=band.fair,
            high=band.high,
        )


class HistoryPointResponse(BaseModel):
    date: dt.date
    close: Decimal


class PeriodResponse(BaseModel):
    start: dt.date
    end: dt.date


class ProjectionResponse(BaseModel):
    symbol_id: UUID
    currency: str
    """ISO 4217 code of the Symbol's currency: the prices, history and targets are in it."""
    last_price_date: dt.date
    data_age_seconds: int
    period: PeriodResponse
    """The resolved analysis period; `history` covers exactly these dates."""
    period_preset: PeriodPreset | None
    """Null for a custom period."""
    window: SellWindowResponse
    window_end: dt.date
    suggested_period: PeriodPreset
    models: list[ModelProjectionResponse]
    consensus: ConsensusResponse
    target_source: TargetSourceResponse
    thresholds: ThresholdsBody
    """The stored Label thresholds the label was classified with."""
    history: list[HistoryPointResponse]
    bands: list[BandResponse]

    @classmethod
    def of(cls, projection: Projection) -> ProjectionResponse:
        source = projection.target_source
        return cls(
            symbol_id=projection.symbol_id.value,
            currency=projection.currency.code,
            last_price_date=projection.last_price_date,
            data_age_seconds=int(projection.data_age.total_seconds()),
            period=PeriodResponse(start=projection.period.start, end=projection.period.end),
            period_preset=projection.period_preset,
            window=SellWindowResponse(
                amount=projection.window.amount, unit=_UNIT_PARAMS[projection.window.unit]
            ),
            window_end=projection.window_end,
            suggested_period=projection.suggested_period,
            models=[ModelProjectionResponse.of(m) for m in projection.models],
            consensus=ConsensusResponse.of(projection.consensus),
            target_source=TargetSourceResponse(
                default_model=source.default_model,
                targets=TargetsResponse.of(source.targets),
                score=source.score,
                label=source.label,
                notices=[NoticeResponse.of(n) for n in source.notices],
                accuracy=AccuracyResponse.of(_measured(source.accuracy)),
                high_vs_last_close=source.high_vs_last_close,
                summary=source.summary,
            ),
            thresholds=ThresholdsBody(
                lower=projection.thresholds.lower, upper=projection.thresholds.upper
            ),
            history=[HistoryPointResponse(date=d, close=c) for d, c in projection.history],
            bands=[BandResponse.of(b) for b in projection.bands],
        )


class SuggestedPeriodResponse(BaseModel):
    period: PeriodPreset


def _project(request: Request, session: DbSession) -> ProjectSymbol:
    return ProjectSymbol(
        MarketdataPriceSeries(request.app.state.marketdata_api),
        SqlValuationSettingsRepository(session),
        SqlProjectionCache(session),
        request.app.state.clock,
        request.app.state.compute,
    )


def _suggest(session: DbSession) -> SuggestPeriod:
    return SuggestPeriod(SqlValuationSettingsRepository(session))


def _invalid(field: str, msg: str) -> ProblemError:
    return ProblemError(
        422,
        "Request validation failed.",
        errors=[{"loc": ["query", field], "msg": msg, "type": "value_error"}],
    )


# 1 week to 5 years: 260 is the longest window in weeks. Bounding the integer here keeps a huge
# value a 422 instead of overflowing SellWindow's nominal-days check; months and years over 5
# years still fail there.
_MAX_WINDOW_AMOUNT = 260
type WindowAmountParam = Annotated[
    int, Query(description="Sell window length", ge=1, le=_MAX_WINDOW_AMOUNT)
]


def _window(amount: int, unit: WindowUnitParam) -> SellWindow:
    try:
        return SellWindow(amount, _UNITS[unit])
    except InvalidValueError as e:
        raise _invalid("window", str(e)) from e


def _period(
    preset: PeriodPreset | None, start: dt.date | None, end: dt.date | None
) -> AnalysisPeriod | None:
    """None when the caller gave neither: the settings' suggestion applies."""
    if preset is not None and (start is not None or end is not None):
        raise _invalid("period", "Give a period preset or from and to, not both.")
    if preset is not None:
        return AnalysisPeriod.of(preset)
    if start is None and end is None:
        return None
    if start is None or end is None:
        raise _invalid("from" if start is None else "to", "from and to go together.")
    try:
        return AnalysisPeriod.custom(DateRange(start, end))
    except InvalidValueError as e:
        raise _invalid("from", str(e)) from e


@router.get(
    "/symbols/{symbol_id}/projection",
    responses={
        404: {"model": ProblemDetails, "description": "Unknown Symbol or no prices stored yet"},
        422: {"model": ValidationProblem, "description": "Invalid window or period"},
    },
)
async def get_projection(
    symbol_id: UUID,
    use_case: Annotated[ProjectSymbol, Depends(_project)],
    window: WindowAmountParam = 1,
    window_unit: WindowUnitParam = WindowUnitParam.MONTHS,
    period: PeriodPreset | None = None,
    from_: Annotated[dt.date | None, Query(alias="from")] = None,
    to: dt.date | None = None,
) -> ProjectionResponse:
    """All four models, the consensus and the target source for a period and a sell window.

    Without `period`, `from` and `to` the period suggested for the window applies.
    """
    sell_window = _window(window, window_unit)
    analysis = _period(period, from_, to)
    try:
        projection = await use_case.execute(SymbolId(symbol_id), analysis, sell_window)
    except SymbolNotFoundError as e:
        raise ProblemError(404, "Symbol not found.") from e
    except NoPricesError as e:
        raise ProblemError(404, "This Symbol has no prices yet.") from e
    except InvalidPeriodError as e:
        raise _invalid("period", str(e)) from e
    return ProjectionResponse.of(projection)


@router.get(
    "/suggested-period",
    responses={422: {"model": ValidationProblem, "description": "Invalid window"}},
)
async def get_suggested_period(
    suggest: Annotated[SuggestPeriod, Depends(_suggest)],
    window: WindowAmountParam = 1,
    window_unit: WindowUnitParam = WindowUnitParam.MONTHS,
) -> SuggestedPeriodResponse:
    """The analysis period the rule suggests for a sell window."""
    return SuggestedPeriodResponse(period=await suggest.execute(_window(window, window_unit)))


class LabelResponse(BaseModel):
    """A Symbol's current label for the 1-month window's suggested period."""

    symbol_id: UUID
    name: str
    label: ValuationLabel
    score: int
    """-100 (underpriced) to +100 (overpriced)."""
    period: PeriodPreset
    last_price_date: dt.date

    @classmethod
    def of(cls, item: NamedLabel) -> LabelResponse:
        view = item.label
        return cls(
            symbol_id=view.symbol_id.value,
            name=item.name,
            label=view.label,
            score=view.score,
            period=view.period,
            last_price_date=view.last_price_date,
        )


class LabelPageResponse(CursorPage[LabelResponse]):
    """A page of labels, with what the whole board says so the page need not read every entry."""

    oldest_last_price_date: dt.date | None = None
    """The oldest close any label of the whole board rests on; null for an empty board."""
    shared_period: PeriodPreset | None = None
    """The analysis period every label of the whole board uses; null when they differ."""


def _list_labels(request: Request, session: DbSession) -> ListLabels:
    return ListLabels(
        SqlLabelBoardReader(session), MarketdataSymbolCatalog(request.app.state.marketdata_api)
    )


@router.get(
    "/labels",
    responses={422: {"model": ValidationProblem, "description": "Invalid cursor or limit"}},
)
async def list_labels(
    query: Annotated[ListLabels, Depends(_list_labels)],
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> LabelPageResponse:
    """The label board: each added Symbol's current label and score, with its name."""
    try:
        page = await query(cursor=cursor, limit=limit)
    except InvalidCursorError as e:
        raise invalid_cursor_problem() from e
    return LabelPageResponse(
        items=[LabelResponse.of(i) for i in page.items],
        next_cursor=page.next_cursor,
        oldest_last_price_date=page.oldest_last_price_date,
        shared_period=page.shared_period,
    )

"""HTTP adapter of the valuation module: the valuation settings (a full document)."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.platform.database import DbSession
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.problems import ProblemDetails, ProblemError, ValidationProblem
from app.shared_kernel.errors import InvalidValueError
from app.valuation.adapters.outbound.settings_store import SqlValuationSettingsRepository
from app.valuation.application.errors import StaleSettingsError
from app.valuation.application.get_valuation_settings import GetValuationSettings
from app.valuation.application.reset_valuation_settings import (
    GetDefaultValuationSettings,
    ResetValuationSettings,
)
from app.valuation.application.results import ValuationSettingsView
from app.valuation.application.update_valuation_settings import UpdateValuationSettings
from app.valuation.domain.analysis_period import PeriodPreset, PeriodSuggestionRule
from app.valuation.domain.consensus import MAX_WEIGHT, ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models.monte_carlo import MAX_PATHS, MIN_PATHS, MonteCarloParams
from app.valuation.domain.models.record_high import RecordHighParams
from app.valuation.domain.models.technical import MIN_INDICATOR_LENGTH, TechnicalParams
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.sell_window import DAYS_PER_MONTH, DAYS_PER_YEAR
from app.valuation.domain.target_source import Consensus, DefaultModel
from app.valuation.domain.valuation import LabelThresholds
from app.valuation.domain.valuation_settings import (
    InvalidSettingsError,
    ModelParameters,
    Sections,
)

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/valuation/settings", tags=["valuation"])

_WHOLE_TOLERANCE = 1e-9

type Weight = Annotated[Decimal, Field(ge=0, le=MAX_WEIGHT, decimal_places=2)]
type MinPoints = Annotated[int, Field(ge=1)]


class WeightsBody(BaseModel):
    """Weight of each model in the consensus in percent, 0 to 100 with 2 decimals; the four total
    100. 0 leaves a model out."""

    trend_channel: Weight
    monte_carlo: Weight
    record_high: Weight
    technical: Weight


class ThresholdsBody(BaseModel):
    """Scores above `upper` are overpriced, below `lower` underpriced."""

    lower: int
    upper: int


class TechnicalParamsBody(BaseModel):
    bollinger_length: int = Field(ge=MIN_INDICATOR_LENGTH)
    bollinger_width: float = Field(ge=0, allow_inf_nan=False)
    rsi_length: int = Field(ge=MIN_INDICATOR_LENGTH)
    moving_average_length: int = Field(ge=MIN_INDICATOR_LENGTH)


class ParametersBody(BaseModel):
    trend_channel_k: float = Field(gt=0, allow_inf_nan=False)
    """Channel half-width in sigmas."""
    monte_carlo_paths: int = Field(ge=MIN_PATHS, le=MAX_PATHS)
    technical: TechnicalParamsBody


class PeriodStepBody(BaseModel):
    max_days: float = Field(gt=0, allow_inf_nan=False)
    """Sell windows up to this many days get `period`."""
    period: PeriodPreset


class PeriodRuleBody(BaseModel):
    """Steps in strictly increasing `max_days`; a longer window gets `longer`."""

    steps: list[PeriodStepBody]
    longer: PeriodPreset


class MinPointsBody(BaseModel):
    """Closes below which a model carries a too-few-data warning."""

    trend_channel: MinPoints
    monte_carlo: MinPoints
    record_high: MinPoints
    technical: MinPoints


class _SettingsFields(BaseModel):
    default_model: ModelId | None
    """The model whose targets and score drive the label; null for the consensus."""
    weights: WeightsBody
    thresholds: ThresholdsBody
    parameters: ParametersBody
    period_rule: PeriodRuleBody
    min_points: MinPointsBody


def _section[T](field: tuple[str, ...], build: Callable[[], T]) -> T:
    """Build a domain value; a broken rule names `field` unless it already names a narrower one."""
    try:
        return build()
    except InvalidSettingsError:
        raise
    except InvalidValueError as e:
        raise InvalidSettingsError(str(e), field) from e


class ValuationSettingsBody(_SettingsFields):
    settings_version: int | None = None
    """The version this edit started from (as read); a newer stored version is a 409. Leave
    it out to overwrite whatever is stored."""

    def to_domain(self) -> Sections:
        """The sections for `UpdateValuationSettings`; raises `InvalidValueError`."""
        tech = self.parameters.technical
        return {
            "target_source": (
                Consensus() if self.default_model is None else DefaultModel(self.default_model)
            ),
            "weights": ModelWeights({m: getattr(self.weights, m.value) for m in ModelId}),
            "thresholds": _section(
                ("thresholds",),
                lambda: LabelThresholds(self.thresholds.lower, self.thresholds.upper),
            ),
            "parameters": ModelParameters(
                trend_channel=TrendChannelParams(k=self.parameters.trend_channel_k),
                monte_carlo=MonteCarloParams(paths=self.parameters.monte_carlo_paths),
                record_high=RecordHighParams(),
                technical=_section(
                    ("parameters", "technical"), lambda: TechnicalParams(**tech.model_dump())
                ),
            ),
            "period_rule": _section(
                ("period_rule",),
                lambda: PeriodSuggestionRule(
                    steps=tuple((s.max_days, s.period) for s in self.period_rule.steps),
                    longer=self.period_rule.longer,
                ),
            ),
            "min_points": {m: getattr(self.min_points, m.value) for m in ModelId},
        }


class WeightShareBody(BaseModel):
    """A model's fractions (0 to 1) of the consensus targets and of the consensus score."""

    targets: Decimal
    score: Decimal
    """Always 0 for Monte Carlo: it gives targets but no score."""


class WeightSharesBody(BaseModel):
    trend_channel: WeightShareBody
    monte_carlo: WeightShareBody
    record_high: WeightShareBody
    technical: WeightShareBody


class PeriodRuleLabelsBody(BaseModel):
    """The Period step labels: one per step of `period_rule`, in order, and the longer step."""

    steps: list[str]
    longer: str


class ValuationSettingsResponse(_SettingsFields):
    settings_version: int
    """Goes up by one on every change; 0 until the first save."""
    weight_shares: WeightSharesBody
    """Each model's share of the targets and of the score, derived from `weights`."""
    weight_total: Decimal
    """The weights summed, in percent (100.00 on every saved document)."""
    weight_share_total: WeightShareBody
    """The Weight share total: the shares summed before rounding (1 with any weight above 0)."""
    period_rule_labels: PeriodRuleLabelsBody
    """Each step of `period_rule` in words ("Up to 1 month", "Longer than 2 years")."""


def _close(value: float) -> bool:
    return value >= 1 and abs(value - round(value)) < _WHOLE_TOLERANCE


def _plural(count: int, unit: str) -> str:
    return f"{count} {unit}" if count == 1 else f"{count} {unit}s"


def _window_words(max_days: float) -> str:
    """A step's upper bound in whole years, else whole months, else days."""
    if _close(years := max_days / DAYS_PER_YEAR):
        return _plural(round(years), "year")
    if _close(months := max_days / DAYS_PER_MONTH):
        return _plural(round(months), "month")
    return f"{max_days:g} days"


def _period_rule_labels(rule: PeriodSuggestionRule) -> PeriodRuleLabelsBody:
    words = [_window_words(max_days) for max_days, _ in rule.steps]
    return PeriodRuleLabelsBody(
        steps=[f"Up to {w}" for w in words],
        longer=f"Longer than {words[-1]}" if words else "Any window",
    )


def _document(settings: ValuationSettingsView) -> ValuationSettingsResponse:
    source = settings.target_source
    tech = settings.parameters.technical
    rule = settings.period_rule
    return ValuationSettingsResponse(
        default_model=source.model_id if isinstance(source, DefaultModel) else None,
        weights=WeightsBody(**{m.value: settings.weights.of(m) for m in ModelId}),
        weight_total=settings.weights.total,
        thresholds=ThresholdsBody(lower=settings.thresholds.lower, upper=settings.thresholds.upper),
        parameters=ParametersBody(
            trend_channel_k=settings.parameters.trend_channel.k,
            monte_carlo_paths=settings.parameters.monte_carlo.paths,
            technical=TechnicalParamsBody(
                bollinger_length=tech.bollinger_length,
                bollinger_width=tech.bollinger_width,
                rsi_length=tech.rsi_length,
                moving_average_length=tech.moving_average_length,
            ),
        ),
        period_rule=PeriodRuleBody(
            steps=[PeriodStepBody(max_days=d, period=p) for d, p in rule.steps],
            longer=rule.longer,
        ),
        min_points=MinPointsBody(**{m.value: n for m, n in settings.min_points.items()}),
        settings_version=settings.settings_version,
        weight_shares=WeightSharesBody(
            **{
                m.value: WeightShareBody(
                    targets=settings.weight_shares[m].targets,
                    score=settings.weight_shares[m].score,
                )
                for m in ModelId
            }
        ),
        weight_share_total=WeightShareBody(
            targets=settings.weight_share_total.targets,
            score=settings.weight_share_total.score,
        ),
        period_rule_labels=_period_rule_labels(rule),
    )


def _get(session: DbSession) -> GetValuationSettings:
    return GetValuationSettings(SqlValuationSettingsRepository(session))


def _update(request: Request, session: DbSession) -> UpdateValuationSettings:
    return UpdateValuationSettings(
        SqlValuationSettingsRepository(session),
        OutboxEventPublisher(session, "valuation", request.app.state.dispatcher.wake),
        request.app.state.clock,
        request.app.state.ids,
    )


def _reset(request: Request, session: DbSession) -> ResetValuationSettings:
    return ResetValuationSettings(_update(request, session))


@router.get("/defaults")
async def get_default_valuation_settings() -> ValuationSettingsResponse:
    """The defaults the reset restores, as a document at version 0."""
    return _document(GetDefaultValuationSettings()())


@router.post("/reset")
async def reset_valuation_settings(
    command: Annotated[ResetValuationSettings, Depends(_reset)],
) -> ValuationSettingsResponse:
    """Replace the whole document with the defaults. Already at the defaults: nothing changes."""
    return _document(ValuationSettingsView.of(await command()))


@router.get("")
async def get_valuation_settings(
    query: Annotated[GetValuationSettings, Depends(_get)],
) -> ValuationSettingsResponse:
    return _document(await query())


@router.put(
    "",
    responses={
        409: {"model": ProblemDetails, "description": "The settings changed since they were read"},
        422: {"model": ValidationProblem, "description": "Invalid settings"},
    },
)
async def update_valuation_settings(
    body: ValuationSettingsBody,
    command: Annotated[UpdateValuationSettings, Depends(_update)],
) -> ValuationSettingsResponse:
    """Replace the whole document. Changing nothing publishes nothing."""
    try:
        settings = await command(expected_version=body.settings_version, **body.to_domain())
    except StaleSettingsError as e:
        raise ProblemError(
            409, "The settings changed since you read them; reload and try again."
        ) from e
    except InvalidValueError as e:
        field = e.field if isinstance(e, InvalidSettingsError) else ()
        raise ProblemError(
            422,
            "Request validation failed.",
            errors=[{"loc": ["body", *field], "msg": str(e), "type": "value_error"}],
        ) from e
    return _document(ValuationSettingsView.of(settings))

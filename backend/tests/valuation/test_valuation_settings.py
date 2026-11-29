"""The ValuationSettings aggregate: invariants and change reporting (domain seam)."""

import math
from decimal import Decimal

import pytest

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.analysis_period import PeriodPreset, PeriodSuggestionRule
from app.valuation.domain.consensus import MAX_WEIGHT, ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models.monte_carlo import MonteCarloParams
from app.valuation.domain.models.technical import TechnicalParams
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.target_source import DefaultModel
from app.valuation.domain.valuation import LabelThresholds
from app.valuation.domain.valuation_settings import ModelParameters, ValuationSettings


def _weights(**by_model: float) -> ModelWeights:
    return ModelWeights({ModelId(name): Decimal(str(w)) for name, w in by_model.items()})


def test_the_defaults_start_at_version_zero():
    settings = ValuationSettings()

    assert settings.settings_version == 0
    assert settings.parameters.trend_channel.k == 1.0
    assert settings.parameters.monte_carlo.paths == 10_000


def test_weights_must_total_exactly_100_and_the_message_names_the_total():
    with pytest.raises(InvalidValueError, match=r"99\.99"):
        ValuationSettings(weights=_weights(trend_channel=24.99))


def test_weights_totalling_100_are_accepted():
    ValuationSettings(
        weights=_weights(trend_channel=33.34, monte_carlo=33.33, record_high=33.33, technical=0)
    )


def test_a_weight_above_the_cap_is_rejected():
    with pytest.raises(InvalidValueError):
        ModelWeights({ModelId.TREND_CHANNEL: MAX_WEIGHT * 2})


def test_huge_finite_weights_cannot_make_the_consensus_nan():
    from app.valuation.domain.consensus import consensus
    from app.valuation.domain.model_result import ModelResult
    from app.valuation.domain.valuation import TargetPrices

    results = [
        ModelResult(ModelId.TREND_CHANNEL, TargetPrices(1.0, 2.0, 3.0), score=10.0),
        ModelResult(ModelId.TECHNICAL, TargetPrices(2.0, 3.0, 4.0), score=20.0),
    ]
    weights = ModelWeights({ModelId.TREND_CHANNEL: MAX_WEIGHT, ModelId.TECHNICAL: MAX_WEIGHT})

    result = consensus(results, weights)

    assert result.targets is not None and math.isfinite(result.targets.fair)


def test_only_monte_carlo_weighted_is_rejected():
    zero = {m: Decimal(0) for m in ModelId if m is not ModelId.MONTE_CARLO}

    with pytest.raises(InvalidValueError):
        ValuationSettings(weights=ModelWeights({**zero, ModelId.MONTE_CARLO: 100}))


def test_monte_carlo_weight_zero_with_others_positive_is_fine():
    ValuationSettings(
        weights=_weights(monte_carlo=0.0, trend_channel=50.0, record_high=25.0, technical=25.0)
    )


@pytest.mark.parametrize("paths", [999, 50_001])
def test_paths_outside_the_range_are_rejected(paths: int):
    with pytest.raises(InvalidValueError):
        ValuationSettings(parameters=ModelParameters(monte_carlo=MonteCarloParams(paths=paths)))


@pytest.mark.parametrize("paths", [1_000, 50_000])
def test_paths_on_the_bounds_are_accepted(paths: int):
    ValuationSettings(parameters=ModelParameters(monte_carlo=MonteCarloParams(paths=paths)))


def test_k_must_be_above_zero():
    with pytest.raises(InvalidValueError):
        ValuationSettings(parameters=ModelParameters(trend_channel=TrendChannelParams(k=0.0)))


@pytest.mark.parametrize("field", ["bollinger_length", "rsi_length", "moving_average_length"])
def test_technical_lengths_below_two_are_rejected(field: str):
    with pytest.raises(InvalidValueError):
        ValuationSettings(parameters=ModelParameters(technical=TechnicalParams(**{field: 1})))


@pytest.mark.parametrize(
    ("model", "floor"),
    [
        (ModelId.TREND_CHANNEL, 3),
        (ModelId.MONTE_CARLO, 3),
        (ModelId.RECORD_HIGH, 2),
        (ModelId.TECHNICAL, 200),
    ],
)
def test_minimum_points_below_the_hard_floor_are_rejected(model: ModelId, floor: int):
    base = ValuationSettings()

    with pytest.raises(InvalidValueError):
        ValuationSettings(min_points={**base.min_points, model: floor - 1})
    ValuationSettings(min_points={**base.min_points, model: floor})


def test_the_technical_floor_follows_the_lengths():
    short = ModelParameters(technical=TechnicalParams(moving_average_length=50))
    base = ValuationSettings()

    ValuationSettings(parameters=short, min_points={**base.min_points, ModelId.TECHNICAL: 50})


def test_minimum_points_cannot_be_changed_in_place():
    settings = ValuationSettings()

    with pytest.raises(TypeError):
        settings.min_points[ModelId.TREND_CHANNEL] = 1  # type: ignore[index]  # pyright: ignore[reportIndexIssue]


def test_minimum_points_do_not_follow_the_dict_they_were_built_from():
    points = dict(ValuationSettings().min_points)
    settings = ValuationSettings(min_points=points)

    points[ModelId.TREND_CHANNEL] = 1

    assert settings.min_points[ModelId.TREND_CHANNEL] == 250


def test_minimum_points_must_name_every_model():
    with pytest.raises(InvalidValueError):
        ValuationSettings(min_points={ModelId.TREND_CHANNEL: 250})


def test_thresholds_minus_ten_and_plus_five_are_accepted():
    ValuationSettings(thresholds=LabelThresholds(-10, 5))


def test_an_update_changing_only_thresholds_reports_thresholds():
    current = ValuationSettings(settings_version=3)

    update = current.update(thresholds=LabelThresholds(-20, 40))

    assert update.changed == ("thresholds",)
    assert update.settings.settings_version == 4
    assert update.settings.thresholds == LabelThresholds(-20, 40)


def test_an_update_reports_every_changed_section_in_a_fixed_order():
    current = ValuationSettings()

    update = current.update(
        target_source=DefaultModel(ModelId.TECHNICAL),
        weights=_weights(technical=40.0, trend_channel=20.0, monte_carlo=20.0, record_high=20.0),
        parameters=ModelParameters(trend_channel=TrendChannelParams(k=2.0)),
        period_rule=PeriodSuggestionRule(longer=PeriodPreset.TEN_YEARS),
        min_points={**current.min_points, ModelId.TREND_CHANNEL: 100},
    )

    assert update.changed == (
        "target_source",
        "weights",
        "parameters",
        "period_rule",
        "min_points",
    )


def test_an_update_changing_nothing_keeps_the_version():
    current = ValuationSettings(settings_version=2)

    update = current.update(thresholds=current.thresholds)

    assert update.changed == ()
    assert update.settings == current


def test_an_update_enforces_the_invariants():
    with pytest.raises(InvalidValueError):
        ValuationSettings().update(parameters=ModelParameters(monte_carlo=MonteCarloParams(5)))

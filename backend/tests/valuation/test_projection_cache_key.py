"""The cache key: model parameters hashed canonically; weights and thresholds stay out."""

from dataclasses import replace

from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models.monte_carlo import MonteCarloParams
from app.valuation.domain.models.technical import TechnicalParams
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.projection_cache import (
    RESULT_VERSION,
    RESULT_VERSION_WITHOUT_ACCURACY,
    parameters_hash,
)
from app.valuation.domain.valuation import LabelThresholds
from app.valuation.domain.valuation_settings import ModelParameters, ValuationSettings


def test_the_hash_is_a_sha256_hex_digest_and_stable() -> None:
    first = parameters_hash(ValuationSettings(), ModelId.TREND_CHANNEL)

    assert len(first) == 64
    assert first == parameters_hash(ValuationSettings(), ModelId.TREND_CHANNEL)


def test_a_changed_model_parameter_changes_only_that_models_hash() -> None:
    base = ValuationSettings()
    params = replace(base.parameters, trend_channel=TrendChannelParams(k=2.0))
    changed = replace(base, parameters=params)

    assert parameters_hash(changed, ModelId.TREND_CHANNEL) != parameters_hash(
        base, ModelId.TREND_CHANNEL
    )
    for model in (ModelId.MONTE_CARLO, ModelId.RECORD_HIGH, ModelId.TECHNICAL):
        assert parameters_hash(changed, model) == parameters_hash(base, model)


def test_paths_and_technical_lengths_change_their_models_hash() -> None:
    base = ValuationSettings()
    paths = replace(base, parameters=ModelParameters(monte_carlo=MonteCarloParams(paths=5_000)))
    tech = replace(base, parameters=ModelParameters(technical=TechnicalParams(rsi_length=10)))

    assert parameters_hash(paths, ModelId.MONTE_CARLO) != parameters_hash(base, ModelId.MONTE_CARLO)
    assert parameters_hash(tech, ModelId.TECHNICAL) != parameters_hash(base, ModelId.TECHNICAL)


def test_a_changed_minimum_data_points_changes_that_models_hash() -> None:
    base = ValuationSettings()
    changed = replace(base, min_points={**base.min_points, ModelId.MONTE_CARLO: 90})

    assert parameters_hash(changed, ModelId.MONTE_CARLO) != parameters_hash(
        base, ModelId.MONTE_CARLO
    )
    assert parameters_hash(changed, ModelId.TECHNICAL) == parameters_hash(base, ModelId.TECHNICAL)


def test_weights_and_thresholds_are_not_part_of_any_hash() -> None:
    base = ValuationSettings()
    changed = replace(
        base,
        weights=ModelWeights(
            {
                ModelId.TREND_CHANNEL: 40,
                ModelId.MONTE_CARLO: 20,
                ModelId.RECORD_HIGH: 20,
                ModelId.TECHNICAL: 20,
            }
        ),
        thresholds=LabelThresholds(lower=-30, upper=30),
    )

    for model in ModelId:
        assert parameters_hash(changed, model) == parameters_hash(base, model)


def test_entries_with_and_without_accuracy_never_share_a_result_version() -> None:
    # One source of truth: a bump of RESULT_VERSION moves both, and they always differ.
    assert RESULT_VERSION_WITHOUT_ACCURACY == -RESULT_VERSION
    assert RESULT_VERSION_WITHOUT_ACCURACY != RESULT_VERSION

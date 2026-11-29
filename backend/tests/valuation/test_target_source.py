"""Target-source resolution (spec 08 Grill Decisions 13 and 14, plan shared contract)."""

from dataclasses import replace
from decimal import Decimal

import pytest

from app.valuation.domain.consensus import ConsensusResult, ModelWeights, consensus
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.target_source import (
    Consensus,
    DefaultModel,
    NoticeKind,
    TargetSourceNotice,
    resolve_target_source,
)
from app.valuation.domain.valuation import LabelThresholds, TargetPrices, ValuationLabel

TREND = ModelResult(ModelId.TREND_CHANNEL, TargetPrices(90.0, 100.0, 110.0), score=50.0)
MONTE_CARLO = ModelResult(ModelId.MONTE_CARLO, TargetPrices(80.0, 100.0, 120.0))
RECORD_HIGH = ModelResult.no_value(ModelId.RECORD_HIGH, "too few closes")
RECORD_HIGH_OK = ModelResult(ModelId.RECORD_HIGH, TargetPrices(95.0, 100.0, 105.0), score=70.0)
TECHNICAL_LONG_WINDOW = ModelResult.no_value(
    ModelId.TECHNICAL, "targets only for windows up to 3 months", score=-10.0
)
TECHNICAL = ModelResult(ModelId.TECHNICAL, TargetPrices(95.0, 100.0, 105.0), score=-10.0)
THRESHOLDS = LabelThresholds()


def test_consensus_source_takes_targets_and_rounded_score_with_its_label() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH, TECHNICAL)
    agreed = consensus(results, ModelWeights())

    resolved = resolve_target_source(results, agreed, Consensus(), THRESHOLDS, ModelWeights(), "3Y")

    assert resolved.source == Consensus()
    assert resolved.targets == agreed.targets
    assert resolved.score == 20
    assert resolved.label is ValuationLabel.ON_PRICE
    assert resolved.notices == ()


def test_default_technical_without_targets_takes_consensus_targets_and_keeps_its_score() -> None:
    results = (TREND, MONTE_CARLO, TECHNICAL_LONG_WINDOW)
    agreed = consensus(results, ModelWeights())

    resolved = resolve_target_source(
        results, agreed, DefaultModel(ModelId.TECHNICAL), THRESHOLDS, ModelWeights(), "3Y"
    )

    assert resolved.targets == agreed.targets
    assert resolved.score == -10
    assert resolved.label is ValuationLabel.ON_PRICE
    assert resolved.notices == (
        TargetSourceNotice(NoticeKind.TARGETS_FROM_CONSENSUS, ModelId.TECHNICAL),
    )


def test_default_monte_carlo_keeps_its_targets_and_takes_the_consensus_score() -> None:
    results = (TREND, MONTE_CARLO, TECHNICAL)
    agreed = consensus(results, ModelWeights())

    resolved = resolve_target_source(
        results, agreed, DefaultModel(ModelId.MONTE_CARLO), THRESHOLDS, ModelWeights(), "3Y"
    )

    assert resolved.targets == MONTE_CARLO.targets
    assert resolved.score == 20
    assert resolved.notices == (
        TargetSourceNotice(NoticeKind.SCORE_FROM_CONSENSUS, ModelId.MONTE_CARLO),
    )


def test_default_model_with_targets_and_score_needs_no_notice() -> None:
    results = (TREND, MONTE_CARLO)
    agreed = consensus(results, ModelWeights())

    resolved = resolve_target_source(
        results, agreed, DefaultModel(ModelId.TREND_CHANNEL), THRESHOLDS, ModelWeights(), "3Y"
    )

    assert resolved.targets == TREND.targets
    assert resolved.score == 50
    assert resolved.label is ValuationLabel.OVERPRICED
    assert resolved.notices == ()


def test_default_model_missing_from_the_results_falls_back_on_both() -> None:
    results = (TREND,)
    agreed = consensus(results, ModelWeights())

    resolved = resolve_target_source(
        results, agreed, DefaultModel(ModelId.RECORD_HIGH), THRESHOLDS, ModelWeights(), "3Y"
    )

    assert resolved.targets == TREND.targets
    assert resolved.score == 50
    assert [notice.kind for notice in resolved.notices] == [
        NoticeKind.TARGETS_FROM_CONSENSUS,
        NoticeKind.SCORE_FROM_CONSENSUS,
    ]


def test_consensus_without_a_value_gives_no_targets_score_or_label() -> None:
    agreed = ConsensusResult(targets=None, score=None, models_used=())

    resolved = resolve_target_source(
        (RECORD_HIGH,), agreed, Consensus(), THRESHOLDS, ModelWeights(), "3Y"
    )

    assert resolved.targets is None
    assert resolved.score is None
    assert resolved.label is None


@pytest.mark.parametrize(
    ("raw", "score", "label"),
    [
        (33.5, 34, ValuationLabel.OVERPRICED),
        (32.5, 32, ValuationLabel.ON_PRICE),
        (-33.5, -34, ValuationLabel.UNDERPRICED),
    ],
)
def test_score_is_rounded_half_even_before_the_label(
    raw: float, score: int, label: ValuationLabel
) -> None:
    agreed = ConsensusResult(targets=None, score=raw, models_used=(ModelId.TREND_CHANNEL,))

    resolved = resolve_target_source((), agreed, Consensus(), THRESHOLDS, ModelWeights(), "3Y")

    assert resolved.score == score
    assert resolved.label is label


def test_a_notice_names_the_default_model() -> None:
    notice = TargetSourceNotice(NoticeKind.SCORE_FROM_CONSENSUS, ModelId.MONTE_CARLO)

    assert "Monte Carlo (GBM)" in notice.text


def test_default_monte_carlo_takes_the_consensus_score_even_if_it_carries_one() -> None:
    scored = ModelResult(ModelId.MONTE_CARLO, TargetPrices(80.0, 100.0, 120.0), score=90.0)
    results = (TREND, scored, TECHNICAL)
    agreed = consensus(results, ModelWeights())

    resolved = resolve_target_source(
        results, agreed, DefaultModel(ModelId.MONTE_CARLO), THRESHOLDS, ModelWeights(), "3Y"
    )

    assert resolved.score == 20
    assert resolved.notices == (
        TargetSourceNotice(NoticeKind.SCORE_FROM_CONSENSUS, ModelId.MONTE_CARLO),
    )


def _summary(
    results: tuple[ModelResult, ...],
    source: Consensus | DefaultModel,
    weights: ModelWeights,
    period: str = "3Y",
) -> str:
    agreed = consensus(results, weights)
    return resolve_target_source(results, agreed, source, THRESHOLDS, weights, period).summary


def _few(model: ModelResult) -> ModelResult:
    warning = ModelWarning.too_few_data(model.model, have=127, need=250)
    return replace(model, warnings=(warning,))


def test_the_summary_names_the_one_model_without_targets_and_the_re_weighting() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL_LONG_WINDOW)

    assert _summary(results, Consensus(), ModelWeights()) == (
        "Technical indicators gives no targets for this window, the others are re-weighted"
    )


def test_the_summary_joins_three_names_with_commas_and_and() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH, TECHNICAL_LONG_WINDOW)
    weights = ModelWeights({ModelId.TREND_CHANNEL: 0})

    assert _summary(results, Consensus(), weights) == (
        "Record high / drawdown and Technical indicators give no targets for this window, "
        "the others are re-weighted"
    )
    all_but_one = (
        ModelResult.no_value(ModelId.TREND_CHANNEL, "x"),
        ModelResult.no_value(ModelId.MONTE_CARLO, "x"),
        RECORD_HIGH,
        TECHNICAL_LONG_WINDOW,
    )
    assert _summary(all_but_one, Consensus(), ModelWeights()) == (
        "Log-linear trend channel, Monte Carlo (GBM), Record high / drawdown and "
        "Technical indicators give no targets for this window, the others are re-weighted"
    )


def test_the_summary_counts_the_models_with_too_few_data_points_in_the_period() -> None:
    results = (_few(TREND), MONTE_CARLO, _few(RECORD_HIGH_OK), _few(TECHNICAL))

    assert _summary(results, Consensus(), ModelWeights(), "6M") == (
        "three models have too few data points in 6M"
    )


def test_the_summary_of_one_model_with_too_few_data_points_is_singular() -> None:
    results = (_few(TREND), MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL)

    assert _summary(results, Consensus(), ModelWeights(), "6M") == (
        "one model has too few data points in 6M"
    )


def test_a_model_without_targets_comes_before_too_few_data_points() -> None:
    results = (_few(TREND), MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL_LONG_WINDOW)

    assert _summary(results, Consensus(), ModelWeights(), "6M") == (
        "Technical indicators gives no targets for this window, the others are re-weighted"
    )


def test_the_summary_without_a_problem_names_the_weighting() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL)

    assert _summary(results, Consensus(), ModelWeights()) == (
        "equal weights, Monte Carlo not in the score"
    )


def test_a_set_equal_within_the_percent_rounding_is_called_equal_weights() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL)
    weights = ModelWeights(
        {
            ModelId.TREND_CHANNEL: Decimal("33.34"),
            ModelId.MONTE_CARLO: 0,
            ModelId.RECORD_HIGH: Decimal("33.33"),
            ModelId.TECHNICAL: Decimal("33.33"),
        }
    )

    assert _summary(results, Consensus(), weights) == (
        "equal weights, Monte Carlo (GBM) left out by weight 0"
    )


def test_weights_further_apart_than_the_percent_rounding_are_your_weights() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL)
    weights = ModelWeights(
        {
            ModelId.TREND_CHANNEL: Decimal("33.35"),
            ModelId.MONTE_CARLO: Decimal("33.33"),
            ModelId.RECORD_HIGH: Decimal("33.33"),
            ModelId.TECHNICAL: 0,
        }
    )

    assert _summary(results, Consensus(), weights).startswith("your weights")


def test_the_summary_names_models_left_out_by_weight_zero() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL)
    weights = ModelWeights({ModelId.MONTE_CARLO: 0, ModelId.TREND_CHANNEL: 3})

    assert _summary(results, Consensus(), weights) == (
        "your weights, Monte Carlo (GBM) left out by weight 0"
    )


def test_the_summary_with_every_weight_at_zero_says_no_model_counts() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL)
    weights = ModelWeights({m: 0 for m in ModelId})

    assert _summary(results, Consensus(), weights) == (
        "every weight is 0, so no model counts in the consensus"
    )


def test_the_summary_of_a_default_model_with_its_own_targets_names_it() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH, TECHNICAL)

    assert _summary(results, DefaultModel(ModelId.TREND_CHANNEL), ModelWeights()) == (
        "your default model, Log-linear trend channel"
    )


def test_the_summary_of_a_default_monte_carlo_says_the_score_comes_from_the_consensus() -> None:
    results = (TREND, MONTE_CARLO, RECORD_HIGH, TECHNICAL)

    assert _summary(results, DefaultModel(ModelId.MONTE_CARLO), ModelWeights()) == (
        "your default model, Monte Carlo (GBM), gives no score; the score comes from the consensus"
    )


def test_a_model_with_weight_zero_and_too_few_data_points_is_not_counted() -> None:
    results = (_few(TREND), MONTE_CARLO, RECORD_HIGH_OK, TECHNICAL)
    weights = ModelWeights({ModelId.TREND_CHANNEL: 0})

    assert _summary(results, Consensus(), weights, "6M") == (
        "equal weights, Monte Carlo not in the score, Log-linear trend channel left out by weight 0"
    )


def test_only_the_weighted_models_with_too_few_data_points_are_counted() -> None:
    results = (_few(TREND), MONTE_CARLO, _few(RECORD_HIGH_OK), TECHNICAL)
    weights = ModelWeights({ModelId.TREND_CHANNEL: 0})

    assert _summary(results, Consensus(), weights, "6M") == (
        "one model has too few data points in 6M"
    )

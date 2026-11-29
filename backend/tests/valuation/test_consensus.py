"""Consensus and target-source resolution (spec 08 Grill Decision 13, plan shared contract)."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.consensus import ModelWeights, consensus, default_weights
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.valuation import TargetPrices

TREND = ModelResult(ModelId.TREND_CHANNEL, TargetPrices(90.0, 100.0, 110.0), score=50.0)
MONTE_CARLO = ModelResult(ModelId.MONTE_CARLO, TargetPrices(80.0, 100.0, 120.0))
RECORD_HIGH = ModelResult.no_value(ModelId.RECORD_HIGH, "too few closes")
TECHNICAL = ModelResult(ModelId.TECHNICAL, TargetPrices(95.0, 100.0, 105.0), score=-10.0)
RESULTS = (TREND, MONTE_CARLO, RECORD_HIGH, TECHNICAL)


def test_equal_weights_average_targets_and_scores_of_models_with_a_value() -> None:
    result = consensus(RESULTS, ModelWeights())

    assert result.targets is not None
    assert result.targets.low == pytest.approx(88.3333, abs=1e-4)
    assert result.targets.fair == pytest.approx(100.0)
    assert result.targets.high == pytest.approx(111.6667, abs=1e-4)
    assert result.score == pytest.approx(20.0)
    assert result.models_used == (ModelId.TREND_CHANNEL, ModelId.MONTE_CARLO, ModelId.TECHNICAL)


def test_weights_re_weight_targets_and_monte_carlo_never_counts_in_the_score() -> None:
    weights = ModelWeights(
        {
            ModelId.TREND_CHANNEL: Decimal("2.0"),
            ModelId.MONTE_CARLO: Decimal("1.0"),
            ModelId.RECORD_HIGH: Decimal("1.0"),
            ModelId.TECHNICAL: Decimal("1.0"),
        }
    )

    result = consensus(RESULTS, weights)

    assert result.targets is not None
    assert result.targets.low == pytest.approx(88.75)
    assert result.targets.high == pytest.approx(111.25)
    assert result.score == pytest.approx(30.0)


def test_no_model_with_a_value_gives_a_consensus_without_targets_and_score() -> None:
    result = consensus((RECORD_HIGH,), ModelWeights())

    assert result.targets is None
    assert result.score is None
    assert result.models_used == ()


def test_every_remaining_weight_zero_gives_a_consensus_without_targets_and_score() -> None:
    weights = ModelWeights({model: Decimal(0) for model in ModelId})

    result = consensus(RESULTS, weights)

    assert result.targets is None
    assert result.score is None
    assert result.models_used == ()


_price = st.floats(min_value=0.01, max_value=1e6, allow_nan=False, allow_infinity=False)
_score = st.one_of(st.none(), st.floats(min_value=-100.0, max_value=100.0, allow_nan=False))


@st.composite
def _model_result(draw: st.DrawFn, model: ModelId) -> ModelResult:
    if draw(st.booleans()):
        low, fair, high = sorted(draw(st.tuples(_price, _price, _price)))
        targets = TargetPrices(low, fair, high)
        return ModelResult(
            model, targets, score=None if model is ModelId.MONTE_CARLO else draw(_score)
        )
    return ModelResult.no_value(model, "no value", score=draw(_score))


_results = st.tuples(*(_model_result(model) for model in ModelId))


@given(results=_results, weight=st.decimals(min_value="0.01", max_value="100", places=2))
def test_equal_weights_keep_consensus_targets_within_the_model_values(
    results: tuple[ModelResult, ...], weight: Decimal
) -> None:
    agreed = consensus(results, ModelWeights({model: weight for model in ModelId}))

    with_targets = [r.targets for r in results if r.targets is not None]
    if agreed.targets is None:
        assert not with_targets
    else:
        for part in ("low", "fair", "high"):
            values = [getattr(t, part) for t in with_targets]
            assert min(values) <= getattr(agreed.targets, part) <= max(values)
        assert agreed.targets.low <= agreed.targets.fair <= agreed.targets.high
    if agreed.score is not None:
        scores = [r.score for r in results if r.score is not None]
        assert min(scores) <= agreed.score <= max(scores)
        assert -100.0 <= agreed.score <= 100.0


@pytest.mark.parametrize("weight", [Decimal("-0.5"), Decimal("NaN"), Decimal("Infinity")])
def test_model_weights_reject_a_negative_or_non_finite_weight(weight: Decimal) -> None:
    with pytest.raises(InvalidValueError):
        ModelWeights({ModelId.TECHNICAL: weight})


def test_model_weights_reject_a_float() -> None:
    with pytest.raises(InvalidValueError, match="Decimal"):
        ModelWeights({ModelId.TECHNICAL: 25.0})  # pyright: ignore[reportArgumentType]


def test_the_default_weights_total_exactly_100() -> None:
    assert ModelWeights().total == Decimal(100)
    assert [ModelWeights().of(m) for m in ModelId] == [Decimal("25.00")] * len(ModelId)


@pytest.mark.parametrize("count", [3, 6, 7])
def test_default_weights_total_100_for_any_number_of_models(count: int) -> None:
    shares = default_weights([f"m{i}" for i in range(count)])

    assert sum(shares.values(), Decimal(0)) == Decimal(100)
    values = list(shares.values())
    assert len(set(values[1:])) == 1  # only the first key takes the remainder


def test_target_shares_split_the_weights_over_all_four_models() -> None:
    weights = ModelWeights(
        {
            ModelId.TREND_CHANNEL: 1,
            ModelId.MONTE_CARLO: 1,
            ModelId.RECORD_HIGH: 1,
            ModelId.TECHNICAL: 1,
        }
    )

    assert weights.target_share(ModelId.MONTE_CARLO) == pytest.approx(0.25)
    assert weights.target_share(ModelId.TECHNICAL) == pytest.approx(0.25)


def test_score_shares_leave_monte_carlo_out_and_re_weight_the_rest() -> None:
    weights = ModelWeights(
        {
            ModelId.TREND_CHANNEL: 2,
            ModelId.MONTE_CARLO: 25,
            ModelId.RECORD_HIGH: 1,
            ModelId.TECHNICAL: 1,
        }
    )

    assert weights.score_share(ModelId.MONTE_CARLO) == 0.0
    assert weights.score_share(ModelId.TREND_CHANNEL) == pytest.approx(0.5)
    assert weights.score_share(ModelId.RECORD_HIGH) == pytest.approx(0.25)
    assert weights.target_share(ModelId.MONTE_CARLO) == pytest.approx(25 / 29)


def test_shares_are_zero_when_no_weight_is_left() -> None:
    weights = ModelWeights({m: 0 for m in ModelId})

    assert weights.target_share(ModelId.TREND_CHANNEL) == 0.0
    assert weights.score_share(ModelId.TREND_CHANNEL) == 0.0


def test_shares_from_percentages_equal_the_old_relative_shares() -> None:
    relative = ModelWeights(
        {
            ModelId.TREND_CHANNEL: 2,
            ModelId.MONTE_CARLO: 1,
            ModelId.RECORD_HIGH: 1,
            ModelId.TECHNICAL: 4,
        }
    )
    percent = ModelWeights(
        {
            ModelId.TREND_CHANNEL: 25,
            ModelId.MONTE_CARLO: Decimal("12.5"),
            ModelId.RECORD_HIGH: Decimal("12.5"),
            ModelId.TECHNICAL: 50,
        }
    )

    for model in ModelId:
        assert percent.target_share(model) == pytest.approx(relative.target_share(model))
        assert percent.score_share(model) == pytest.approx(relative.score_share(model))
    assert percent.target_share(ModelId.TECHNICAL) == pytest.approx(0.5)
    assert percent.of(ModelId.MONTE_CARLO) == Decimal("12.5")
    assert consensus(RESULTS, percent).targets == consensus(RESULTS, relative).targets


def test_model_weights_reject_more_than_two_decimals() -> None:
    with pytest.raises(InvalidValueError):
        ModelWeights({ModelId.TECHNICAL: Decimal("25.005")})

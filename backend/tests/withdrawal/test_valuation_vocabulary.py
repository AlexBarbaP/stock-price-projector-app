"""The withdrawal domain's own `ValuationLabel` and `LabelThresholds` (ADR 0049) stay in step
with `valuation`'s published ones, which the adapter maps by value."""

from dataclasses import fields

from app.valuation.application.api import LabelThresholds as SourceThresholds
from app.valuation.application.api import ValuationLabel as SourceLabel
from app.withdrawal.adapters.outbound.valuation_reader import label_of
from app.withdrawal.domain.portfolio_label import LabelThresholds, ValuationLabel


def test_every_label_maps_by_value_both_ways():
    assert {label.value for label in SourceLabel} == {label.value for label in ValuationLabel}
    assert [label_of(label).value for label in SourceLabel] == [
        label.value for label in SourceLabel
    ]


def test_thresholds_have_the_same_fields_and_defaults():
    def shape(cls: type) -> list[tuple[str, object]]:
        return [(f.name, f.default) for f in fields(cls)]

    assert shape(LabelThresholds) == shape(SourceThresholds)


def test_thresholds_classify_every_score_alike():
    ours, theirs = LabelThresholds(-20, 40), SourceThresholds(-20, 40)

    for score in range(-100, 101):
        assert ours.classify(score).value == theirs.classify(score).value

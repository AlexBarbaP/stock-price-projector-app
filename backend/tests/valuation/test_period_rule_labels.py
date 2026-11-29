"""Period step labels: built by valuation's application layer, next to the other derived fields."""

from dataclasses import replace

from app.valuation.application.results import PeriodRuleLabelsView, ValuationSettingsView
from app.valuation.domain.analysis_period import PeriodPreset, PeriodSuggestionRule
from app.valuation.domain.valuation_settings import ValuationSettings


def _labels(rule: PeriodSuggestionRule | None = None) -> PeriodRuleLabelsView:
    settings = ValuationSettings()
    if rule is not None:
        settings = replace(settings, period_rule=rule)
    return ValuationSettingsView.of(settings).period_rule_labels


def test_the_default_steps_are_named_in_whole_months_and_years() -> None:
    labels = _labels()

    assert labels.steps == ("Up to 1 month", "Up to 6 months", "Up to 2 years")
    assert labels.longer == "Longer than 2 years"


def test_a_step_that_is_not_whole_months_or_years_is_named_in_days() -> None:
    rule = PeriodSuggestionRule(
        steps=(
            (45.0, PeriodPreset.ONE_YEAR),
            (91.3125, PeriodPreset.THREE_YEARS),
            (365.25, PeriodPreset.THREE_YEARS),
        )
    )

    labels = _labels(rule)

    assert labels.steps == ("Up to 45 days", "Up to 3 months", "Up to 1 year")
    assert labels.longer == "Longer than 1 year"


def test_a_rule_without_steps_says_any_window() -> None:
    labels = _labels(PeriodSuggestionRule(steps=()))

    assert labels.steps == ()
    assert labels.longer == "Any window"

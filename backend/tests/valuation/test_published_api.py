"""What specs 10, 11 and 12 import from valuation's published interface (plan 08)."""

from app.valuation.application import api


def test_sell_window_presets_are_published() -> None:
    assert [str(w) for w in api.SELL_WINDOW_PRESETS] == ["1M", "3M", "6M", "1Y", "2Y", "5Y"]


def test_value_objects_other_specs_use_are_re_exported() -> None:
    assert api.SellWindow.months(1) in api.SELL_WINDOW_PRESETS
    assert api.LabelThresholds().classify(50) is api.ValuationLabel.OVERPRICED

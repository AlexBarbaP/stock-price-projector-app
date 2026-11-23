# 01: Valuation value objects, window and period rules, period suggestion, seed derivation

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Shared contract for the model tickets" and "Contracts with other specs" are binding)

**What to build:** The value objects of the shared contract in `app.valuation.domain` (`ModelId`, `PriceSeries`, `SellWindow` with `PRESETS` and `LONGEST`, `PeriodPreset`, `AnalysisPeriod`, `PeriodSuggestionRule`, `Horizon`, `TargetPrices`, `ValuationScore`, `ValuationLabel`, `LabelThresholds`, `ModelWarning`, `ModelResult`) and `derive_seed`. Add numpy (named in the stack PRD) as an exactly pinned backend dependency. Export `SELL_WINDOW_PRESETS` from `app.valuation.application.api`.

**Blocked by:** None - can start immediately

**Status:** open

- [ ] numpy added to `backend/pyproject.toml` with an exact pin (`==`), `uv.lock` updated; no pandas or scipy
- [ ] Invariants enforced at construction: `TargetPrices(low=101, fair=100, high=110)` raises; `ValuationScore(100.5)` raises; `LabelThresholds(lower=10, upper=33)` raises; `SellWindow(0, WEEKS)` and `SellWindow(61, MONTHS)` raise, `SellWindow(5, YEARS)` is allowed; a `PriceSeries` with unsorted dates, a zero or a NaN close raises
- [ ] `SellWindow.end_date`: 2 weeks from 2026-11-20 → 2026-12-04; 1 month from 2026-01-31 → 2026-02-28; 1 month from 2024-01-31 → 2024-02-29; 1 year from 2024-02-29 → 2025-02-28
- [ ] Constructors `SellWindow.weeks(n)`, `.months(n)`, `.years(n)`; `SellWindow`, `LabelThresholds` and `ValuationLabel` re-exported from `app.valuation.application.api` (specs 10 and 11 use them)
- [ ] `SellWindow.is_short()`: 13 weeks and 3 months true; 14 weeks, 4 months and 1 year false
- [ ] `Horizon` from last date 2026-11-20 (a Friday) and 2 weeks: end 2026-12-04, steps 10, years = 14 ÷ 365.25
- [ ] `PeriodSuggestionRule` default: 4 weeks → 1Y; 1 month → 1Y; 5 weeks → 3Y; 6 months → 3Y; 7 months → 5Y; 104 weeks → 5Y; 2 years → 5Y; 25 months → Max; the presets 1M, 3M, 6M, 1Y, 2Y, 5Y suggest 1Y, 3Y, 3Y, 5Y, 5Y, Max; a rule with non-increasing steps raises
- [ ] `AnalysisPeriod.resolve` with first 2010-01-04 and last 2026-11-20: 1Y → 2025-11-21…2026-11-20; 6M → 2026-05-21…2026-11-20; Max → 2010-01-04…2026-11-20; 10Y on a series starting 2020-01-02 clamps to 2020-01-02; a custom range ending 2026-11-21 raises
- [ ] `LabelThresholds` default classify: 34 overpriced, 33 on price, −33 on price, −34 underpriced
- [ ] `derive_seed` is stable (a committed literal expected value for one fixed input), changes when any of the four inputs changes, and `salt` changes it
- [ ] Hypothesis: any valid window's end date is after the base date and `nominal_days` ≤ 5 × 365.25; `TargetPrices` accepts every sorted triple of positive floats
- [ ] The architecture rule "no clock or randomness" also bans `numpy.random.default_rng` and `numpy.random.seed` calls in domain code (planted-violation case in `test_guards.py`); `numpy.random.Generator` as a type stays allowed
- [ ] Glossary: new terms added before use (Model result, Horizon, Consensus, Default model, Label thresholds, Period suggestion rule, Label board)
- [ ] ADR "Valuation model conventions" (window counted from the last price date, nominal days, 365.25-day years, weekday steps, ddof 0, rounding of scores and probabilities, seed derivation) added to the index

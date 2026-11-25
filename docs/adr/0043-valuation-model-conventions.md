# 0043. Valuation model conventions

- **Status:** accepted
- **Date:** 2026-11-25

## Context

Spec 08 adds four valuation models (trend channel, Monte Carlo, record high, technical) that share one contract, and spec 09 backtests them. Money is `Decimal` (ADR 0004), but model maths needs floats and numpy, and Monte Carlo must give the same numbers for the same inputs so results can be cached and repeated. The domain must stay free of I/O, clock and randomness sources. See `docs/plans/08-valuation-projections/plan.md` ("Shared contract").

## Decision

- **Float inside, Decimal at the boundary.** Models work on `float` and numpy arrays (`PriceSeries` holds a read-only float64 array). The use case converts marketdata's `Decimal` rows to a `PriceSeries` once on the way in and converts target prices to `Decimal` once on the way out. numpy is pinned (`numpy==2.5.5`, already in the lock through yfinance's pandas) so seeded streams stay stable.
- **Seeded generator is injected.** The domain never calls `numpy.random.default_rng` (an architecture rule checks this). The use case builds the `numpy.random.Generator` and passes it in. The seed comes from `derive_seed(symbol_id, period, window, last_date, salt="")`: the first 8 bytes, big-endian unsigned, of SHA-256 over `symbol|period|window|last_date[|salt]`. Period text is the preset value (`1Y`) or `start..end` ISO dates; window text is `<amount><W|M|Y>` (`1M`). Spec 09 uses the salt `backtest`.
- **Horizon counts from the last price date**, not from today. Steps are weekdays after the last price date up to and including the window's end date; years are calendar days / 365.25. Public holidays are not removed.
- **`ModelResult` invariants** are enforced at construction: a no-value reason is present exactly when targets are absent; the score, when present, is within -100..100; `touch_probability` is allowed only for Monte Carlo and must be within 0..1. A gap is therefore never mistaken for a value. `TargetPrices` need low <= fair <= high, all finite and above 0.
- **Value objects are submodules** of `app.valuation.domain` (`valuation`, `sell_window`, `analysis_period`, `horizon`, `price_series`, `model_result`, `seed`); `domain/__init__.py` stays empty as the module template requires. Period presets are the enum `6M, 1Y, 3Y, 5Y, 10Y, MAX`; `AnalysisPeriod.length_days` measures the resolved range, so `MAX` has a length.

## Consequences

Model functions are pure and repeatable: same series, horizon, parameters and seed give the same result, which makes the projection cache and spec 09's backtests sound. Models cannot be given Decimals, and any new boundary must convert once. Changing the seed text or the numpy version changes every Monte Carlo number, so it needs a cache result-version bump. Counting weekdays only is an approximation of trading days, accepted for projection steps.

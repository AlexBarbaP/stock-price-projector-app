# 0044. Valuation model conventions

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

## Update 2026-11-26

Task 08-15 (today's price anchor) and the milestone review add these conventions.

- **Today's price travels on `Horizon.last_close`.** `Horizon.of(window, last_date, last_close)` carries the last close of the whole series, dated `last_date`; it must be finite and above 0. Models read today's price from `horizon.last_close`, never from the last close of the period slice they are given.
- **The period is what models learn from; projection and score start from the last close** (spec 08, Grill Decisions 1 and 11). With a Custom period that ends before the last price date, the fit uses only the period's closes, but bands start at today's price and the score compares today's price with the model. The trend channel scores today's close against the trend extrapolated to the last price date, in sigmas times 50, capped at +/-100.
- **Nominal days.** Time in model maths is calendar days (`date` differences, weekends included), also for the trend channel's x axis. Horizon years are calendar days / 365.25; projection steps are weekdays (see above). Neither removes public holidays.
- **Population sigma.** Standard deviations of log residuals use the population form (`ddof=0`, numpy's default), not the sample form. A residual spread below 1e-9 counts as an exact fit: the channel has no width and the score is 0.
- **Rounding at the boundary.** Models keep unrounded floats. `ProjectSymbol` rounds target prices and the touch probability to 4 dp (`round_price`, half-even, via `Decimal`), and scores to whole numbers with Python's `round()`, which is half-even. The target source rounds its own score the same way before choosing its label. Rounding happens once, when a result becomes a view.
- **`window` is bounded 1..260** on the HTTP adapter (weeks, months or years; outside the range is a 422). The sell window itself stays capped at 5 years.

### Record high model

Task 08-07 (spec 08, Grill Decisions 3 and 12). The model is deterministic and has no parameters.

- **Growth.** g is the CAGR of the period, first to last close, with years = calendar days / 365.25. It is compounded over the sell window: growth factor (1+g)^t, t in horizon years.
- **Targets.** Record high = max(period high, today's close); the maximum with today's close matters when a Custom period ends before the last price date. Fair = today's close x (1+g)^t. High = record high x (1+g)^t. Low = fair x (1 - median daily drawdown), where a daily drawdown is 1 - close / running maximum since the period start.
- **Score.** 100 - 200 x F, with F = days with a drawdown below today's / days with a drawdown below the deepest, capped at 1. A record gives +100, the deepest drawdown or worse gives -100, and a period that never fell gives +100.
- **Limits.** At least 2 closes (hard floor); fewer than the minimum points adds a too-few-data warning. If the exponent leaves a safe float range the result is no value with the score kept.

### Technical model

Task 08-08 adds these conventions for the technical model.

- **Indicators run on the period's closes plus today's close.** Today's close (`horizon.last_close`) is appended as the newest value, or replaces the period's last close when the period ends on the last price date.
- **A missing score with targets present is signalled by the too-few-data warning** (targets need 20 closes, the score needs 200).
- **No targets when the lower Bollinger band is at or below 0**; the model then has no Target prices.

### Cleanup

Tasks 08-16 and 08-17.

- **Trend channel with no spread.** When the residual spread is zero (an exact fit), the score is +100 or -100 when today's close is off the fitted trend, and 0 when it is within 1e-9 in log terms. Any real distance is infinite sigmas on a channel of no width, so the sigma cap applies.
- **Touch probability.** `ProjectSymbol` rounds it to 4 dp, half-even, through a small `_probability` helper beside `round_price`.
- **Monte Carlo paths are capped at 50,000** for the live projection and the settings (P1: 50,000 paths take about 0.75 s against the 1 s budget; a second timing test runs at the cap). The published `simulate_gbm` keeps its own 1..100,000 limit (ADR 0045).

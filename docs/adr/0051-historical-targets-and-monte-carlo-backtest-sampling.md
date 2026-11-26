# 0051. Historical targets and Monte Carlo backtest sampling

- **Status:** accepted
- **Date:** 2026-11-26

## Context

Spec 09 (model accuracy) backtests each valuation model: for every evaluation date in a price series it needs the target the model would have produced on that date, using only data up to that date. Running the live models once per date is too slow on a 30-year series (about 7,500 dates), and the Monte Carlo model also needs a reproducible random stream. Tickets 02 (trend channel, record high) and 03 (Monte Carlo, technical) built these historical-target functions. Review notes and decisions for both are in `.backlog/09/`.

## Decision

**Layout and signature.** Each model has one module in `valuation/domain/historical_targets/` (`trend_channel.py`, `record_high.py`, `monte_carlo.py`, `technical.py`, shared helpers in `common.py`). All share one signature: `(series, plan, window: SellWindow, params, rng)`. The domain stays pure; the generator is injected.

**No look-ahead.** Each evaluation date gets its own horizon, `Horizon.of(window, date, that date's close)`, so "today" is the evaluation date and the price is that day's close. Targets use only data up to the date.

**Trend channel.** Per-date least squares from cumulative sums (the `t` sums held as int64, so they are exact). When sigma is below 1e-6 the date falls back to the live model.

**Record high.** Drawdowns are computed in a single pass; the live model's padded-row drawdowns are the reference it must match.

**Monte Carlo.**
- Drift and volatility per date come from trailing log returns, using centred cumulative sums. They equal `estimate_gbm` to 1e-12.
- Each date takes 1,000 exact terminal log-normal draws. This is exact for GBM terminal percentiles, so no path simulation is needed.
- Percentiles use partitioned order statistics and match `np.percentile`.
- One injected generator, seeded with `derive_seed(..., salt="backtest")`, draws in date order and in blocks. The stream does not depend on block size.
- Every evaluation date is sampled (no stride). A weekly-stride fallback is the agreed response if performance criterion P1 fails.

**Technical.** Wilder RSI is computed in closed form, restarted per slice, and equals the live model.

**NaN rules.** A fair value is either greater than 0 or NaN.

**Measured timings** (30-year series, Max window): Monte Carlo about 107 to 128 ms, technical about 3.6 ms, trend channel plus record high about 24 ms.

## Consequences

- Backtests are fast enough to run on every date, and a given seed gives the same results regardless of block size.
- Each historical function must be kept equal to its live model; tests compare them (1e-12 for drift and volatility).
- The shared signature lets the backtest runner treat models uniformly.
- Known gap: the sigma < 1e-6 fallback in the trend channel is O(n^2) on flat series. It is left to ticket 04.
- If P1 fails later, switch Monte Carlo to the weekly stride; this needs no change to the stream rule.
- No manual change: nothing here is user-facing yet.

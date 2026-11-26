# 0051. Historical targets and Monte Carlo backtest sampling

- **Status:** accepted
- **Date:** 2026-11-26

## Context

Spec 09 (model accuracy) backtests each valuation model: for every evaluation date in a price series it needs the target the model would have produced on that date, using only data up to that date. Running the live models once per date is too slow on a 30-year series (about 7,500 dates), and the Monte Carlo model also needs a reproducible random stream. Tickets 02 (trend channel, record high) and 03 (Monte Carlo, technical) built these historical-target functions. Review notes and decisions for both are in `.backlog/09/`.

## Decision

**Layout and signature.** Each model has one module in `valuation/domain/historical_targets/` (`trend_channel.py`, `record_high.py`, `monte_carlo.py`, `technical.py`, shared helpers in `common.py`). All share one signature: `(series, plan, window: SellWindow, params, rng)`. The domain stays pure; the generator is injected.

**No look-ahead.** Each evaluation date gets its own horizon, `Horizon.of(window, date, that date's close)`, so "today" is the evaluation date and the price is that day's close. Targets use only data up to the date.

**Trend channel.** Per-date least squares from cumulative sums (the `t` sums held as int64, so they are exact). Residual spread uses blocked subtraction of a reference line (blocks of 128 dates, each removing the exact fit of its first trailing slice); only dates whose spread cannot be decided run the live model (`trend_channel.py`; see the update below).

**Record high.** The live model's padded-row drawdowns are the reference; results are exact, bit-identical to sorting each slice (`record_high.py`). `_expanding` handles Max (and any period clamped to the series start), where every date trails from one start: one pass with a sorted list. `_sliding` handles any other period: dates go in blocks of about the square root of the slice length; `_block` sorts the drawdowns every row shares (the core) once and `_Merged` merges each row's own fringe in. Blocks whose slices do not overlap fall back to `_rows` (padded rows). The worst case is a long decline, where the core is empty.

**Monte Carlo.**
- Drift and volatility per date come from trailing log returns, using centred cumulative sums. They equal `estimate_gbm` to 1e-12.
- Each date takes 1,000 exact terminal log-normal draws, and only the six order statistics the percentiles need are drawn directly (`order_statistics.py`; see the update below). This is exact for GBM terminal percentiles, so no path simulation is needed.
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

## Update 2026-11-26: faster backtests (spec 09 ticket 04)

Ticket 04 wires the backtests into the projection, so P1 now covers them. Three changes keep every evaluation date sampled (no weekly stride) and leave the decisions above in force:

- **Trend channel.** The sigma < 1e-6 per-date fallback to the live model is gone (it was O(n^2) on flat series, the known gap above). `historical_targets/trend_channel.py` now subtracts a reference line in blocks of 128 dates: each block removes the exact fit of its first trailing slice, so the residual spread is computed on small numbers. A spread is trusted only when it is well clear of the rounding bound of the sums; a spread surely below the tolerance becomes 0; only dates that cannot be decided run the live model. The reference uses data up to the block's first date, so there is no look-ahead. Flat and near-flat 30-year series take about 20 ms (they took 7.5 s).
- **Monte Carlo.** `historical_targets/order_statistics.py` draws only the six order statistics the percentiles need (ranks 100/101, 500/501 and 900/901 of 1,000). It draws uniform order statistics by sequential Beta draws and maps them through the normal quantile (AS 241, equal to `statistics.NormalDist.inv_cdf`). The distribution is the same as sorting 1,000 normal draws (tested against sorted draws). The stream rule and seed are unchanged.
- **Sell window.** `SellWindow.end_dates` (`domain/sell_window.py`) is vectorised for the evaluation plan and the historical targets.

Measured P1 timings (projection with accuracy for all four models and the target source, 30-year series): 10,000 paths 0.19 s, 50,000 paths 0.80 s, near-flat series 0.19 s. Before the faster order statistics the 50,000-path case left about 6% headroom (0.88 to 0.92 s).

The "Known gap" in Consequences is closed. `MAX_PATHS` is not lowered.

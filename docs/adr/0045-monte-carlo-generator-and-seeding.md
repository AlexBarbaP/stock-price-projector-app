# 0045. Monte Carlo generator and seeding

- **Status:** accepted
- **Date:** 2026-11-26

## Context

The Monte Carlo model (spec 08, ticket 06) simulates price paths for the valuation, and spec 11 (withdrawal planning) needs the same simulation for portfolio paths with monthly withdrawals. Results must repeat for the same inputs (ADR 0044), the domain may not touch randomness (ADR 0001, architecture tests), and 100,000 paths over 1,200 months must not need a gigabyte of memory.

## Decision

**Model (`domain/gbm.py`, `domain/models/monte_carlo.py`).**
- Geometric Brownian motion is estimated from the closes: drift is the mean daily log return and volatility the population standard deviation (ddof 0). A volatility below 1e-9 counts as 0, so a pure exponential fits exactly despite float noise (the same tolerance idea as the trend channel's).
- Each step multiplies by `exp(drift + sigma * Z)` with `Z` standard normal. Paths start at `horizon.last_close` (today's price) and take `horizon.steps` steps.
- Target prices are the 10th, 50th and 90th percentiles of the terminal prices (low, fair, high). The model gives targets only: no score, so it never carries Consensus weight in the score.
- The touch probability is the share of paths whose maximum over the prices after each step reaches the high target. Today's price is not counted: the question is whether a limit order placed now fills in the window, and today's price is not a future fill.

**Generator and seed.** The domain takes a `numpy.random.Generator` as an argument and never builds one. Only the application layer calls `numpy.random.default_rng`, with the seed from `derive_seed` (symbol, period, window and last price date) for projections, or the request's seed (>= 0) for `simulate_gbm`. Same inputs and the same numpy pin give the same numbers.

**Blocks.** Normals are drawn in blocks of 64 steps in C order, which is the same stream as one big draw, so memory stays bounded and seeded results do not depend on the block size. Paths are 1..100,000.

**`simulate_gbm` contract for spec 11** (`app.valuation.application.simulate_gbm`, request and result types re-exported from `application.api`; the Protocol method on `ValuationApi` is async and the facade delegates later):
- Input: 3 or more positive daily values, start value > 0, monthly withdrawal >= 0, paths 1..100,000, horizon 1..1,200 months, seed >= 0. Invalid values raise `InvalidValueError` at construction.
- Annual drift is the daily drift x 252 and annual volatility the daily one x sqrt(252), both returned as 6 dp Decimals (`ROUND_HALF_EVEN`). The steps are monthly with drift/12 and volatility/sqrt(12), taken from the unrounded floats.
- The withdrawal is taken after each month's growth. A path ends when its value before the withdrawal is short of it; the result is, per path, the months paid in full.

## Consequences

- Spec 11 reuses one tested primitive and gets repeatable runs; the unit tests pin the zero-volatility worked example and the seeded stream.
- Changing the numpy pin, the block size's draw order or the seed derivation changes the numbers; do it only with an ADR update.
- The touch probability reads lower than a count that includes today's price would; the manual says what it means.

## Update 2026-11-29 (spec 14 ticket 12, yearly values)

`simulate_gbm` also returns `yearly_values`: per full year of the horizon (index 0 is the start value), the 10th, 50th and 90th percentile (nearest rank, like the lifetime percentiles) over the paths of the value after that many years of withdrawals (`YearlyValuePercentiles`, re-exported from `application.api`; default empty). The simulation records every 12th step (`record_every`); this draws nothing, so the seeded stream and every other result are unchanged. Each recorded value is capped at 1e15 (`MAX_RECORDED_VALUE`; NaN becomes 0, infinity the cap) so a runaway drift on a short, fast-rising history cannot give an infinite value; row 0 is capped too.

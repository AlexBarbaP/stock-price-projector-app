# 08-15 Models project from today's close, not the period's last close

Fix-forward from the M1 milestone review (`.backlog/08/reviews/M1.md`, finding S1, MUST-FIX), plus S4.

## Problem

`ProjectSymbol` passes the analysis-period slice (`in_period`) to every model. The trend channel scores `residuals[-1]`, so with a custom period that ends before the last price date, "today's price" becomes the period's last close. That breaks Grill Decisions 1 and 11: the models learn from the period but always project and score from the last close. Example: closes 100..108 in the period, then a last close of 200, gives score −79 (underpriced) while the band starts at 200.

Tickets 06–08 (Monte Carlo, record high, technical) inherit the same contract, so fix it before M2.

## What to do

- Carry today's close (the series' last close overall, on `last_date`) to the models. Suggested: `Horizon` already has `last_date`; add `last_close` to it (or an equivalent single carrier). The plan's shared contract says the models read today's price from the last element of `series`; change the model contract so they read it from the carrier instead.
- Trend channel: compute the score from today's close against the fitted trend value at `last_date` (extrapolated when the period ends earlier), using the period's σ. Bands and targets already start from the fitted trend at the window end, so check they still use the right anchor.
- S4: bound the `window` query parameter so a huge integer gives a 422 problem, not a 500 (`OverflowError` in `SellWindow`). Use the published 1-week to 5-year limits.

## Acceptance criteria

- A use-case test with a custom period ending before the last price date: the score and label are computed against the last close, not the period's last close (the example above must not come out underpriced).
- A trend-channel unit test for the same case at the model seam.
- Existing examples (pure exponential, residual example) still pass unchanged.
- `window=999999999999&window_unit=years` gives 422 on `window`.
- `make check` passes; `make codegen` diff committed if the API schema changes.

Doc work (plan contract line, ADR 0044 note) is done by the doc-writer and the close task, not here.

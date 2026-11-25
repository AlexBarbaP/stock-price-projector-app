# 0040. Box 3 estimate rule and the fiscal partner split

- **Status:** accepted
- **Date:** 2026-11-25

## Context

Spec 07 estimates the owner's Box 3 tax for a calendar year from the Value on 1 January and the year's Box 3 rates. The Dutch rules are due to change (the reform), so the rule must be easy to replace. The value needs holdings from Taxation's Holding movements (ADR 0039) and prices from Market Data. A missing price must not produce a tax that looks complete.

## Decision

The rule lives in one pure domain function, `box3_estimate` (`taxation/domain/box3_estimate.py`). The reform replaces that function and nothing around it. It works in `Decimal` and does not round.

- The household allowance is the Tax-free allowance times 2 with a Fiscal partner, times 1 without.
- The Box 3 base is `max(0, value - household allowance)`, floored at 0.
- Household tax is `base x Deemed return x rate`. The owner's share is `base x Owner's allocation x Deemed return x rate`, so the partner split only comes from the allocation.

The Value on 1 January counts holdings strictly before 1 January (`trade_date < 1 January`) and prices each Symbol at its last adjusted close on or before 1 January. The query reads all prices in one `adjusted_close_series_batch` call over a 31-day window ending on 1 January, and makes no call when nothing is held.

If a held Symbol has no close in the window, its line has no price, date or value. The value is the sum of the priced Symbols (a partial value, as in Portfolio value), `no_tax_reason` is `price_missing` and no tax figure is given. Without rates for the year the reason is `no_rates`, which wins over `price_missing`; the value and lines are still given.

Rounding happens once, in the query: money to 2 dp, prices to 4 dp and shares to 6 dp, half-even (ADR 0004).

## Consequences

- One place changes for the reform; seam tests assert the hand-worked cents.
- Because line values and the total are rounded separately, the lines can differ from the total by 0.01. Clients must show the total as given and not re-add lines.
- A distributing ETF's adjusted close is back-adjusted for later distributions, so the price used for a past 1 January can sit below the quoted close and can change after the year ends. This is what the spec and Market Data's interface give; it is an open owner question.
- The 31-day window can mark an illiquid, suspended or delisted ETF as `price_missing` even though an older close exists, which blocks the year's tax. Open owner decision: keep the window and show the reason per line, or add a "last close on or before" read to Market Data.
- A partial value must be shown as incomplete when `no_tax_reason` is `price_missing`.

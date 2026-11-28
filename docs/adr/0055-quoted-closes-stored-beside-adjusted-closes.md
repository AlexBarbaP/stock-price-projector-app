# 0055. Quoted closes stored beside adjusted closes

- **Status:** accepted
- **Date:** 2026-11-28

## Context

Marketdata stores one close per Symbol and day: the provider's Adjusted close (ADR 0040 flagged this as an open owner question). An Adjusted close is right for models, because a series of them reads as total return. It is wrong wherever an amount must be what something was really worth on a day:

- A later 1:10 split rewrites every earlier Adjusted close to a tenth, so the withdrawal baseline would show about +900% against the owner's real sales.
- A distributing ETF's earlier Adjusted closes sit below what was quoted, and they move again with each new distribution, so a past year's Box 3 value on 1 January changes after the year has ended.
- Past days of Portfolio value understate holdings, and performance counts dividends twice, once in the price and once as received.

The provider's daily response already carries both closes; the adapter keeps only the adjusted one. Spec 13 settles the question.

## Decision

Marketdata stores a Quoted close beside the Adjusted close in the same daily price row (a new nullable column), and publishes a second series function for it. Existing functions keep returning Adjusted closes, so valuation, projections, the accuracy check, longevity and the limit-price check do not change.

Box 3, the baseline and past days of Portfolio value read Quoted closes. A day without a Quoted close has no price for them: it is a missing price, and the Adjusted close never stands in for it.

Existing Symbols get their Quoted closes from a one-off re-fetch that runs on its own at start, through the backfill machinery, for every Symbol whose stored days lack one.

## Consequences

- Two kinds of close exist, so every reader names the kind it wants. The glossary defines Adjusted close and Quoted close, and the published interface names both.
- Until the re-fetch finishes, Box 3, the baseline and past Portfolio value show missing prices for the days not yet filled, rather than mixing in adjusted values.
- Rows written after a re-adjustment keep their Quoted close, because a quoted price never changes afterwards; only the Adjusted close is rewritten.
- A separate table was rejected: it would need its own backfill state and upsert path for one extra number per row.

## Update 2026-11-28 (spec 13 ticket 05)

- The Quoted close is derived, not read directly: the provider's chart call is no longer auto-adjusted, and its `Close` is already divided by later splits. The adapter multiplies it by the product of the split ratios after each day, so a later split does not rewrite it. The Adjusted close is the chart's `Adj Close`, unchanged in value.
- The upsert keeps a known Quoted close: `quoted_close = coalesce(new, stored)`. A bar without one never erases it; a bar with one sets it.
- The re-fetch is a separate command run by the start-up job before the daily run. It reuses the backfill (a complete Symbol goes back to backfilling), so a failed fill leaves the Symbol failed and the daily resume retries it.
- Known limit (superseded by the second update below): a Symbol whose days the provider cannot return keeps NULL Quoted closes and was re-fetched at every start.

## Update 2026-11-28 (spec 13 ticket 14)

- A table `marketdata.quoted_fill_attempt` (migration `0008`, one row per Symbol, no foreign key) holds `through_day`: the newest day a Quoted-close re-fetch covered, which is the day of the newest bar the provider returned. A re-backfill only moves it forward. Removing the Symbol deletes the row with its prices.
- The start-up fill skips a Symbol whose days without a Quoted close all lie on or before `through_day`: the provider could not give them, so a later start does not ask again. A day stored after `through_day` without a Quoted close is still filled, so a new gap is retried (one call per start for that edge only).
- A refill of a `complete` Symbol that gets no history at all (a delisted one) records the attempt through the newest due day and returns the Symbol to `complete` (`Symbol.keep_history_after_empty_refill`). It does not turn `failed` and publishes no `PriceUpdateFailed`, so the daily resume (which only touches Symbols that are not `complete`) does not retry it. A provider error during a refill still fails the Symbol as before, and a new Symbol's first backfill with no history still fails with `no_history`.
- Split factors in the adapter now come from every row of the chart, not only the priced ones. A split on a row without a price, or after the last priced row, still multiplies every earlier day's Quoted close.
- Known limit: a delisted Symbol whose single refill meets a transient provider error becomes `failed` with no marker; the daily resume then fails it with `no_history` at each start and daily run until it is removed.


---
id: "D08"
title: Symbol screen with valuation and accuracy
kind: design
depends_on: ["D00", "D04"]
blocks: ["08", "09"]
source_specs: ["08", "09"]
prd_refs: [F16, F17, F18, F19, F20, F21, F22, F35, Q9]
---
# D08 — Symbol screen with valuation and accuracy

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md. This is the app's most important screen: the place where the owner decides whether an ETF is a good sale right now, and at what price.

## Screens and content (from specs 08 and 09)

- **Controls:**
  - Sell window: a number plus weeks, months or years.
  - Analysis period: presets 6M, 1Y, 3Y, 5Y, 10Y, Max, or custom dates.
  - Choosing a window suggests a period ("Suggested: 3Y"); the owner can override it.
  - Changing either one updates the screen without a reload.
- **Chart:**
  - The price over the analysis period, with each model's low / fair / high band projected from today to the end of the window.
  - Models switch on and off; the target source's band is highlighted.
  - A table alternative (Q9).
- **Comparison table:**
  - One row per model: low, fair, high, score, and accuracy (09): hit rate, signed median error of fair, and sample count.
  - The target source in a final, emphasised row.
  - "—" in the value cells with the reason as a note under the model name where a model gives none (Monte Carlo has no score; Technical indicators gives no targets for windows over 3 months). (Spec 14: as the artifact draws it; it was the text "No value".)
  - Monte Carlo also shows the chance of touching the high within the window.
  - A short explanation of hit rate and median error.
- **Valuation gauge:** the target source's score from −100 to +100, the label overpriced / on price / underpriced, and the thresholds (±33).
- **Suggested limit price:** high is the suggested limit sell price.
- **Warnings:**
  - Too few data points for a model in this period.
  - Fallback to consensus when the default model gives no value for this window.
  - Stale data.
- **Advice notice (F35).**

## States

Short window (≤3 months, all four models give targets) versus long window (Technical indicators gives none); default-model fallback notice; too-few-data warning; "not enough history" in accuracy; recalculating (skeletons on the affected parts only); stale data.

## Design prompt

> Using the D00 design system and extending the D04 Symbol screen, design the full **Symbol** screen with valuation for a desktop-only ETF sell-planning app. This screen answers: "Is this ETF expensive right now, and at what limit price should I sell within my window?" Fake data only (Example S&P 500 UCITS ETF, XETRA, EUR, history since 2010).
>
> Layout, top to bottom:
> 1. **Header** (from D04): name, ISIN, exchange, ticker, delayed quote, data-age badge.
> 2. **Controls**: "Sell within" number + weeks/months/years (e.g. 3 months); "Analysis period" segmented presets 6M 1Y 3Y 5Y 10Y Max Custom, with a hint "Suggested for a 3-month window: 3Y" and the ability to override.
> 3. **Summary strip**: the valuation **gauge** (−100 very cheap … +100 very expensive, thresholds at ±33) showing +47 **Overpriced**; the suggested **limit sell price** (the target source's high, e.g. €104.80) with "by 22 Feb 2027"; fair and low beside it; the target source name ("Consensus of 4 models" or "Default model: Log-linear trend channel").
> 4. **Chart**: price over the analysis period, a "today" marker, and per-model low/fair/high bands extending to the end of the window (shaded low–high, dashed fair), one colour per model, toggles in the legend for: Log-linear trend channel, Monte Carlo (GBM), Record high / drawdown, Technical indicators; the target source band emphasised. "Show as table" toggle.
> 5. **Comparison table**: columns Model, Low, Fair, High, Score, Hit rate, Median error, Samples. Rows for the four models; Monte Carlo shows "—" for score with a note "adds targets only" and an extra "Chance to touch high: 38%"; a final emphasised row for the target source. An info tooltip explains "Hit rate: share of past dates where the high was reached within the same window length. Median error: typical distance between the fair target and the actual price at window end."
> 6. **Advice notice**: "Estimates based on historical prices, not investment advice."
>
> Frames: (a) 3-month window, 3Y period, all four models; (b) 1-year window, 5Y period, where Technical indicators shows "No targets for windows over 3 months"; (c) default model with no value for this window → notice "Default model gives no value for this window; showing the consensus instead"; (d) "Only 180 daily closes in 6M — too few for the trend channel" warning; (e) accuracy "Not enough history" for a model; (f) recalculating state after changing the period (skeletons in summary, chart and table only).

## Validation checklist (owner)

- [ ] Within five seconds I can see the label, the limit price and the date it applies to.
- [ ] Four model bands in one chart stay readable, and the toggles help.
- [ ] I understand where models agree and disagree from the table.
- [ ] Accuracy figures are understandable without the PRD.
- [ ] Warnings and the fallback notice are clear but don't dominate.

## Design artifact

- Link: https://claude.ai/artifact/EHXoBTMWeQpKo8RCKj9hhA
- Approved on: 2026-11-22

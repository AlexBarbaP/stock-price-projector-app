---
id: "D09"
title: Withdrawal plan, record sale and plan outcomes
kind: design
depends_on: ["D00", "D02"]
blocks: ["10", "11"]
source_specs: ["10", "11"]
prd_refs: [F12, F23, F24, F25, F26, F27, F29, F30, F35, Q9]
---
# D09 — Withdrawal plan, record sale and plan outcomes

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md.

## Screens and content

- **Withdrawal plan (spec 10):**
  - **Progress summary:** withdrawn so far, the yearly target and the projected year-end total. The target is soft: a shortfall is spread over the months left, never forced, and doesn't carry into next year.
  - **Month table** for the rest of the calendar year. Each month shows:
    - The suggested amount in €.
    - The portfolio label and the scaling applied (×1.5, ×0.75 or ×0).
    - The ETF(s) to sell, most overpriced first.
    - Whole shares and the limit price (the high target for a 1-month window).
    - Underpriced ETFs shown as skipped.
  - **Actions:** a Record sale action per suggested sale; the current month emphasised.
  - **Plan history:** how the plan changed after sales, price updates and settings changes.
  - **Advice notice (F35).**
  - **Empty state:** no yearly target set.
- **Record sale sheet (specs 10 and 04):**
  - Prefilled from the month's suggestion: symbol, shares and limit price. The owner corrects the actual fill price, shares, date and fees.
  - It refuses selling more than is held.
  - The plan updates after saving.
- **Plan outcomes panels (spec 11):**
  - **Baseline comparison per year:** actual average sale price and proceeds against selling the same total in equal monthly amounts at each month's first trading-day close. Chart plus table.
  - **Longevity:** at the yearly target, how many years the portfolio is projected to last, as a median and a pessimistic (10th percentile) case. Monte Carlo over the Max period, with its assumptions shown.
  - Both panels carry the advice notice.

## States

No target set; a month where every ETF is underpriced (nothing to sell: "Skip this month"); shortfall spread; a sale recorded (plan updated toast); baseline with no sales yet; current year partial.

## Design prompt

> Using the D00 design system and the D02 shell, design the **Withdrawal plan** screen, the **Record sale** sheet and the **plan outcomes** panels of a desktop-only ETF sell-planning app. The app never places orders: it suggests, the owner places the limit order at the broker and then records the sale here. Fake data only, EUR.
>
> 1. **Progress summary**: "Withdrawn €14,200 of €24,000 (2026)", "Projected year-end €22,900", progress bar, a note "Soft target — a shortfall is spread over the remaining months, never forced."
> 2. **Month table** (rest of the year, current month emphasised): Month, Portfolio label (badge) and scaling (×1.5 / ×0.75 / ×0), Suggested amount, Sales (one or two lines: ETF name, whole shares, limit price — the high target for a 1-month window), Status (planned / recorded), and a **Record sale** button per sale line. Show an underpriced ETF as "Skipped — underpriced", and a month where everything is underpriced as "Nothing to sell this month".
> 3. **Plan history**: a compact timeline ("21 Nov — sale recorded: 12 × Example S&P 500 @ €98.55, plan recalculated", "20 Nov — prices updated", "1 Nov — target changed to €24,000").
> 4. **Record sale** side sheet, prefilled from the suggestion: Symbol, Shares (12), Price (limit €98.40, editable to the actual fill), Date, Fees; an error "You hold 40 shares; you can't sell 55"; after save a toast "Sale recorded. Plan updated."
> 5. **Plan outcomes**: (a) **Baseline comparison** — per year: actual average sale price vs equal-monthly baseline price, actual proceeds vs baseline proceeds, the difference (+€412, +1.8%), with a small bar chart and "Show as table"; (b) **Longevity** — "At €24,000 a year, the portfolio is projected to last about 19 years (median), 13 years (pessimistic, 10th percentile)", with a fan or distribution chart and an assumptions line ("10,000 simulated paths over the Max period, seeded").
> 6. The advice notice "Estimates based on historical prices, not investment advice." on the plan and on each outcome panel.
> Frames: filled plan; Record sale sheet; oversell error; empty state ("Set a yearly withdrawal target to get a plan" → Settings); outcomes with no sales yet.

## Validation checklist (owner)

- [ ] A month's decision takes minutes: what to sell, how many shares, at what limit.
- [ ] Why the amount is higher or lower this month (the label and scaling) is visible.
- [ ] Recording a sale needs only corrections to the prefilled values.
- [ ] The baseline and longevity results are understandable and clearly estimates.

## Design artifact

- Link: https://claude.ai/artifact/T11Bz5ZhwnJrHiGjb9RAnz
- Approved on: 2026-11-22

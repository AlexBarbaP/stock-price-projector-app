---
id: "15"
title: "Next-year plan preview"
depends_on: ["10", "14"]
prd_refs: [F23, F27, F35, F36, A11, A12]
modules: [withdrawal]
---
# 15 — Next-year plan preview

> Grilled on 2026-11-29; see Grill Decisions.

## Problem Statement

The owner sets Yearly targets for this year and next year in Withdrawal settings (the Selectable years), but the Withdrawal plan screen shows only the current Withdrawal year, from the current month to December (spec 10). In late 2026, with a 2027 target saved, the owner has no way to see what 2027 will look like until 1 January. The target can be set but not checked against anything.

## Solution

The Withdrawal plan screen gets a year switcher that always offers the current year and the next year: `2026 | 2027` until 31 December, `2027 | 2028` from 1 January. The current year is selected by default and shows the plan exactly as today. The next year shows a **Next-year preview**: twelve even monthly amounts (Yearly target ÷ 12, December taking the leftover cents), the target and the total, a link to edit the target in Withdrawal settings, and a note that from 1 January each month's real amount follows the valuation at the time.

When next year has no Yearly target, the preview uses the current year's target and says so. When neither year has one, the tab shows an empty state with a link to Withdrawal settings. Nothing is stored: the preview is computed on each request, and the real plan for that year still starts on 1 January exactly as it does today.

## User Stories

1. As the owner, I want to switch the Withdrawal plan screen between this year and next year, so that I can see next year before it starts.
2. As the owner, I want the switcher to always show this year and next year, so that I can look ahead at any time of year, not only in December.
3. As the owner, I want the switcher to move on with the calendar (2026 | 2027 until 31 December, 2027 | 2028 from 1 January), so that it always means "this year and next".
4. As the owner, I want this year selected when I open the screen, so that the plan I act on is the first thing I see.
5. As the owner, I want this year's tab to stay exactly as it is today, so that nothing I rely on changes.
6. As the owner, I want next year's tab to list all twelve months with an amount each, so that I see how the target spreads over the year.
7. As the owner, I want each month to be the Yearly target divided by 12, so that the preview shows the even default without guessing future valuations.
8. As the owner, I want December to take the leftover cents, so that the twelve months add up to the target exactly.
9. As the owner, I want to see next year's Yearly target and the total of the months, so that I can check them against each other at a glance.
10. As the owner, I want a link to edit next year's target in Withdrawal settings, so that I can adjust it straight from the preview.
11. As the owner, I want a note that from 1 January each month's amount is scaled by the valuation at the time, so that I don't mistake even amounts for the real plan.
12. As the owner, I want no ETFs, shares or limit prices in the preview, so that nothing looks like an order a year early.
13. As the owner, I want the preview to use this year's target when next year has none, labelled as such, so that I see a sensible picture before I set next year's target.
14. As the owner, I want an empty state with a link to Withdrawal settings when neither year has a target, so that I know what to do next.
15. As the owner, I want the preview to reflect a target change as soon as I save it, so that it never shows a stale figure.
16. As the owner, I want the "estimates, not investment advice" notice on the next-year tab too, so that the screen keeps its F35 notice.
17. As the owner, I want the preview to add no entries to the plan history and send no notifications, so that history and alerts stay about the real plan.
18. As the owner, I want next year's real plan to start on 1 January as it does today, so that the preview never interferes with it.
19. As the owner, I want the Dashboard tiles, the Baseline comparison and the Longevity projection unchanged, so that only the plan screen changes.
20. As the owner, I want the next-year tab to load in under a second, so that switching feels instant (F36).

## Implementation Decisions

- **Module:** `withdrawal` only. No other module changes; no cross-module calls beyond what the plan already uses (none are needed: the preview reads only Yearly targets).
- **Domain:** a pure function builds the Next-year preview from a year and an optional target for that year and an optional target for the year before. Output: the year, a status (`ok`, `prefilled`, `no-target`), the target used and the year it came from, and twelve monthly amounts. Monthly amount = `round_money(target ÷ 12)` (ADR 0004, half-even, 2 dp) for January to November; December = target − 11 × that amount. No clock, no I/O; Money stays `Decimal`.
- **Application:** a query use case reads the Yearly targets of the next year and the current year (the current year from the Clock port, Amsterdam date) and calls the domain function. It is a query: no aggregate, no repository write, no Plan snapshot, no event.
- **API:** `GET /api/v1/withdrawal/plan/next-year`, session required. Response: `year`, `status` (`ok` | `prefilled` | `no-target`), `target` (null with `no-target`), `target_year` (the year the target came from; the current year when `prefilled`), `months` (twelve `{month: "YYYY-MM", amount}`; empty with `no-target`), `total`. Money as the plan's other euro fields. In `openapi.json` and the generated client (`make codegen`).
- **Year switcher:** the frontend takes this year and next year from the existing `GET /withdrawal/years` (`current`, `years`), not from the browser clock. This year's tab renders the existing plan; next year's tab calls the new endpoint. The selected tab may live in the route's search params so a reload keeps it.
- **UI:** built from D00 components (segmented control, table, notice, link), no new design artifact. Deviations go into the plan's decision log (W15). The F35 notice stays on both tabs. The `prefilled` state says "Using 2026's target — no target set for 2027 yet" with the settings link. The `no-target` state reuses the current no-target pattern.
- **Schema:** none. Nothing stored, so no migration.
- **Glossary:** "Next-year preview" added.

## Testing Decisions

Good tests check behaviour through the public seam, not internals: amounts in, months out; request in, JSON out; rendered text and roles, not component state.

- **Domain unit tests** (prior art: the `plan_withdrawals` tests and their Hypothesis properties): target €12,000 → twelve × €1,000; €10,000 → eleven × €833.33 and December €833.37; target €0 → twelve × €0; prefilled from the current year; no target in either year → `no-target`, no months. Property: twelve months, every amount ≥ 0, sum equals the target exactly, January to November equal.
- **API tests** (prior art: the withdrawal HTTP tests with the test client and a fixed Clock): next-year target set → `ok`; only the current year set → `prefilled` with `target_year` the current year; none → `no-target`; on 1 January the next year moves on (2027 → 2028); unauthenticated → 401 (covered by the every-endpoint check); no Plan snapshot row and no outbox row written.
- **Component tests** (prior art: `WithdrawalPlanPage.test.tsx`, Vitest + Testing Library with mocked client): the switcher shows the years from `/withdrawal/years`; this year selected by default and unchanged; next year shows twelve months, target, total, settings link and the valuation note; the prefilled label; the empty state; the F35 notice on both tabs.
- **Playwright e2e** (prior art: journey 3): set next year's target in Withdrawal settings, open the Withdrawal plan, switch to next year, see twelve months adding up to the target.

## Acceptance Criteria

- [ ] The Withdrawal plan screen shows a switcher with this year and next year, this year selected; this year's view is unchanged.
- [ ] The years come from `GET /withdrawal/years` and move on at 1 January (Amsterdam date).
- [ ] Next year shows twelve months at target ÷ 12, December taking the leftover cents; the months add up to the target exactly.
- [ ] Next year shows the target, the total, a link to Withdrawal settings and the valuation note; no Suggested sales, shares or limit prices.
- [ ] With no next-year target the preview uses this year's target and says so; with neither, an empty state with a link to Withdrawal settings.
- [ ] `GET /api/v1/withdrawal/plan/next-year` requires a session, is in `openapi.json` and the generated client, stores nothing and publishes no event.
- [ ] Dashboard tiles, plan history, Baseline comparison and Longevity projection are unchanged.
- [ ] The F35 notice shows on both tabs; the next-year tab loads in under 1 s.
- [ ] `docs/manual/` and its `code-area-map.md` describe the switcher and the preview.

## Out of Scope

- Scaling the preview by valuation, or showing Suggested sales, shares or limit prices for next year.
- Projecting holdings after this year's remaining planned sales.
- Storing previews, plan history for next year, events or notifications about it.
- Changing the Dashboard tiles, the Baseline comparison or the Longevity projection.
- Years beyond next year.
- A new or amended design artifact.

## Grill Decisions

1. **Content:** even split, target ÷ 12, no Suggested sales. Chosen over today's label held constant (scaled amounts) and a full projected plan, which would look actionable a year early.
2. **Placement:** a year switcher at the top of the Withdrawal plan screen, not a section or a separate page.
3. **Timing:** always offered; the pair is this year and next year by the Amsterdam date, so from 1 January it is 2027 | 2028.
4. **Storage:** computed on read; no snapshot, history, event or schema change.
5. **No next-year target:** prefill from this year's target, labelled. **Neither year:** empty state with a link to Withdrawal settings.
6. **Rounding:** January to November at `round_money(target ÷ 12)`, December takes the rest.
7. **Extras:** target and total with an edit link, and the valuation note. No scaling range.
8. **Other screens:** unchanged.
9. **Design:** built from D00 components; no D09 amendment.
10. **Test seams:** domain unit, API, component and Playwright e2e.

## Further Notes

- The prefill uses the current year's Yearly target, which the Settings form already offers as the previous year's target for next year.
- No ADR: the decisions are easy to reverse and follow existing patterns (query on read, ADR 0004 rounding).

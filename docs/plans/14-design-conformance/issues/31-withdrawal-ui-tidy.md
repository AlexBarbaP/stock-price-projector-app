# Cleanup: withdrawal plan UI follow-ups

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during the spec 14 build (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, additive backend fields, Decimal money, module boundaries, glossary). An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on; do not stretch the task.

- [ ] **L18** (from task 07, ~60 lines): Reason or score-change field for the 'Why nothing in {month}' sentence (WP-11 note: 'Prices fell after the 3 nov sale; the score is now -36')  
  Where: backend/src/app/withdrawal (PlanMonthResponse)  
  Why: Audit WP-11 says the nothing-to-sell explanation would also need it; not in ticket 07's field list
- [ ] **L46** (from task 18, ~10 lines): Snapshot sheet Status column runs into the sheet's right edge at 1440px  
  Where: frontend/src/features/withdrawal (plan snapshot sheet)  
  Why: Review 18-r2 finding 9; layout polish, not an acceptance criterion
- [ ] **L47** (from task 18, ~0 lines): Test: current month with nothing to sell and carried_in > 0 shows shortfall and 'Why nothing in' lines together  
  Where: frontend/src/features/withdrawal/WithdrawalPlanPage.test.tsx  
  Why: Review 18-r2 finding 10; untested combination
- [ ] **L48** (from task 18, ~0 lines): Test the '− sales' fallback wording on the Why card for snapshots without the sales/dividends split  
  Where: frontend/src/features/withdrawal/WithdrawalPlanPage.test.tsx  
  Why: Review 18-r2 finding 11
- [ ] **L49** (from task 19, ~80 lines): useRecordSale still polls lifetime snapshots for up to 10 s after a sale; nothing on the page shows snapshots any more (WP-53 section removed)  
  Where: frontend/src/features/withdrawal/useRecordSale.ts and its tests  
  Why: Dead refresh now; removing it changes hook tests beyond this ticket
- [ ] **L50** (from task 19, ~2 lines): Update ADR 0057 to name formatMoneyCompact for the longevity y axis  
  Where: docs/adr/0057-*.md; LongevityChart.tsx  
  Why: Design shows compact euros; ADR says euroAxisLabel (doc-writer owns ADRs)
- [ ] **L51** (from task 19, ~3 lines): Cancel in the Record sale sheet is secondary, designs draw an outline Cancel (WP-68)  
  Where: frontend/src/features/wallet/TransactionFormSheet.tsx:353  
  Why: Design conformance nit; shared sheet also used by other forms
- [ ] **L52** (from task 19, ~15 lines): Baseline treats a year as partial by last_month<12; in December the current year reads as full  
  Where: frontend/src/features/withdrawal/BaselinePanel.tsx, BaselineChart.tsx isPartial  
  Why: Should key on year === plan year; needs a prop through the chart and tests
- [ ] **L53** (from task 19, ~5 lines): Longevity error is a fixed sentence; use problemDetailOr like the baseline (W15)  
  Where: frontend/src/features/withdrawal/LongevityPanel.tsx:290  
  Why: Consistency with decision row 235
- [ ] **L54** (from task 19, ~10 lines): Longevity table view lists ~40 all-zero rows after depletion  
  Where: LongevityPanel.tsx PercentilesTable  
  Why: Owner decision: truncate table or API series after all percentiles reach zero
- [ ] **L55** (from task 19, ~15 lines): Baseline '<year> by ETF' tables cut off the Difference column at 1440px even at 7 columns (they scroll)  
  Where: frontend/src/features/withdrawal/BaselinePanel.tsx  
  Why: Review 19-r2 finding 2
- [ ] **L56** (from task 19, ~15 lines): Month by month table overflows its card once a sale is recorded ('Record sal…' cut off)  
  Where: frontend/src/features/withdrawal/MonthTable.tsx  
  Why: Review 19-r2 finding 3; ticket 18 code
- [ ] **L58** (from task 19, ~15 lines): M4-2 Dashboard tile shows a plain status line after a sale; Plan shows the Sale recorded toast; use one shared confirmation  
  Where: frontend/src/features/dashboard/PlanTiles.tsx:171,209  
  Why: M4 review optional
- [ ] **L60** (from task 19, ~10 lines): M4-4 formatWholeYears rounds to nearest while horizonYears floors; formatYears unused  
  Where: frontend/src/lib/format.ts  
  Why: M4 review optional
- [ ] **L61** (from task 19, ~10 lines): M4-5 Plan history 'Just now' badge compares formatRelative output text  
  Where: frontend/src/features/withdrawal/PlanHistory.tsx:163  
  Why: M4 review optional

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

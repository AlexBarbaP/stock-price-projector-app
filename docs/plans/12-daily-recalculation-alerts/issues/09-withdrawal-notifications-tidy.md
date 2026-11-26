# 12-09 Withdrawal and notifications tidy (cleanup)

Built from spec 12 leftovers (items n4, n5, n15, n16, n18, n20, n21, n30). Backend, plus one frontend nit.

## What to do

- n15: read `latest_plan_month` inside the year's advisory lock, not before RecalculatePlan takes it (`recalculate_daily_plan.py:66`).
- n16: the late-event guard compares months only (`recalculate_daily_plan.py:67`). A late event for an earlier day in the same month must not store a snapshot with withdrawals cut off at that day. Add a test.
- n18: replace the hard-coded month-name list (use the existing Dutch or English formatting helper, whichever the notification texts use). Remove the duplicated query shape in the plan snapshot repository.
- n20: add a two-Symbol chain case for the limit price check that asserts one close-reader call.
- n4: `RaiseNotification` repeats a seven-field parameter list in two places. Introduce one request type.
- n5: in the seam-1 stale-read chain tests from 12-02, change a Tuesday close between runs so the retry test catches a stale read.
- n30: add a whole-chain case that uses real valuation results and stored closes for withdrawal's reads, so the valuation → plan limit → stored close path is tested end to end. If a fake must stay, explain why in a decision.
- n21: put the `Target` icon import in alphabetical order (`frontend/src/features/notifications/kinds.tsx:6`).

## Acceptance criteria

- Each item is done with a test, or recorded as a decision with its reason.
- tests/daily_chain passes in any order, under the per-pass query budget.
- `make check` passes.

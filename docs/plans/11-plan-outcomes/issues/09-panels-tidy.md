# 11-09 Withdrawal panels tidy (cleanup)

Built from spec 11 leftovers (items n13, n14, n18; doc items n1, n7, n12, n17 for the doc-writer). Frontend.

## What to do

- n18: after a recorded sale, the lifetime-snapshot list refetches before the handler has written the new snapshot. Make the refresh show the new snapshot, for example by refetching after `plan_pending` clears or on the plan's refetch, or by a short follow-up invalidation. Test it.
- n14: the longevity panel divides `horizon_months` by 12 for the "50+" and horizon text. Show whole years through a formatter that cannot print "50.5+", or use an API field if one exists. Test it.
- n13: the baseline summary table gets a `<caption>` instead of `aria-label`, and toggling the view no longer rebuilds the chart if that is cheap. Otherwise record a decision.
- Doc-writer items:
  - n1: glossary entries "Baseline comparison" and "First trading-day close".
  - n7: glossary entry "Lifetime snapshot", plus the withdrawal self-subscription in the context map.
  - n12: drop the stale code-area-map row if it is still present.
  - n17: the manual at `withdrawal.md:180` should say that a later split distorts the baseline badly (about +900% for a 1:10 split) and that distributions bias it low. This stays open as an owner question about adjusted versus quoted closes.

## Acceptance criteria

- Each code item is done with an exact-cell or behaviour test, or recorded as a decision.
- `make check` passes.

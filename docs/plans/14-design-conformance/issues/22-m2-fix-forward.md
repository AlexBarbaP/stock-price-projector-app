# 22: M2 fix-forward — plan tile still to sell, one stale signal, refresh after a sale

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Findings:** .backlog/14/reviews/M2.md in the main checkout (M2-1 must-fix; M2-2 and M2-9 folded in)

**What to build:**

- **M2-1.** The Dashboard "This month's plan" tile shows `month.still_to_sell` as its figure (the design's "≈ € 1.976,40" is what is still to sell this month), not `month.amount`. Correct the fixture and the tests that pin the wrong value.
- **M2-2.** The Dashboard decides "stale" one way for the plan: the plan tile's stale mark and the page alert's plan wording follow the plan's own `prices_stale`; the labels footnote and Portfolio value keep their own data's stamps. The page alert never says the plan uses old prices when `prices_stale` is false.
- **M2-9.** Recording a sale from the Dashboard invalidates the holdings query too, so Portfolio value and the ETF count update without a reload.

**Blocked by:** None

**Status:** open

- [ ] Page test with `withdrawn > 0`: the tile shows still to sell, not the month amount (failing first, mutation check)
- [ ] Page test: plan prices fresh while holdings prices are old → no plan-stale wording (failing first)
- [ ] Test: after a recorded sale the holdings query is invalidated
- [ ] Doc-writer: Dashboard manual wording for the plan tile figure

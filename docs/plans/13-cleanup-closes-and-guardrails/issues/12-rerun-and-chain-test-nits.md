# 12: Settings-rerun nits and daily-chain test nits

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decisions 13 and 14 (spec 12 review items N1 to N5, S1, P1 and P2).

- **Comments.** Fix the comments that imply exactly one settings rerun: a failed batch falls back to one rerun per event.
- **New test.** Prove the batched settings rerun used the last save.
- **Chain step.** Its line is correct on a settings rerun: `is_latest` and the correlation id are not claimed when absent. A mixed pass logs `is_latest` correctly.
- **Metrics.** Merge the duplicated metric fields and reflow the docstrings.
- **Whole-chain test.** Assert the limit equals the real valuation high target.
- **Label-change test.** Fix the misleading comment, and give its UPDATE a Symbol filter.

**Blocked by:** 10

**Status:** open

- [ ] The new batched-rerun test fails when the rerun uses the first save (mutation check)
- [ ] The chain-step line test covers a settings rerun
- [ ] Existing tests pass

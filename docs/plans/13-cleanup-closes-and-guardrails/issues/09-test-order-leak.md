# 09: Plan-month alert tests independent of test order

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decision 8.

- The two month-amount tests in the daily-chain plan-month alert expect 9000 but get 12000 when the withdrawal tests run first. They pass in default order. The reset of withdrawal settings in the daily-chain support is already in place, so the leak is elsewhere.
- Find the root cause with the `mattpocock-skills:diagnosing-bugs` loop: reproduce it in the failing order first.
- Fix the leaking state in the code or the fixtures. Never pin the order, and never skip the tests.

**Blocked by:** 04

**Status:** open

- [ ] A reproduction command (`uv run pytest -p randomly ...` or an explicit file order) fails before the fix and passes after it. It is in the report and in a test or conftest comment.
- [ ] The full backend suite passes in default order, and with `-p randomly` on three fixed seeds, listed in the report
- [ ] Mutation check: reintroducing the leak makes the order-reproduction fail

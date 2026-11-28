# 01: ESLint ban on hand-rolled number parsing

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:**
- Feature code can no longer parse numbers by hand. In `frontend/src/features/`, ESLint reports `parseFloat`, a `.replace(",", ".")` call and any `Number(` call as errors. The message points to the shared parsers.
- Add an integer-input parser beside the existing decimal-input parser in the shared lib, with the same null-on-invalid contract. Years and intervals use it.
- Convert every current hit: the two valuation inputs go to the decimal parser; the market-data interval, the taxation year and the Box 3 year select go to the integer parser. Behaviour on the screens stays the same.
- `Number(` on API strings for charts is outside `features/` input handling. If any remain in `features/`, route them through a small named helper rather than disabling the rule.

**Blocked by:** —

**Status:** open

- [ ] A lint fixture, excluded from the normal lint run, proves each banned form is reported, through a Vitest or script test that runs ESLint on it
- [ ] `pnpm --dir frontend run lint` passes with no inline disables of the new rule
- [ ] The integer-input parser has unit tests: valid, empty, spaces, decimal, negative, non-numeric
- [ ] The converted screens' existing tests pass, and the Dutch comma works in the valuation inputs (new test)
- [ ] Mutation-check entry in the report for the lint fixture test

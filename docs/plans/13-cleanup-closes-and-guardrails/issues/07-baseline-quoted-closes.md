# 07: Baseline on Quoted closes, non-EUR refused

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decisions 4 to 6, for the withdrawal baseline.

- First trading-day closes come from `quoted_close_series_batch`. A month without a Quoted close is a missing month.
- A non-EUR close returns the 422 `currency-not-supported` problem (plan Contracts) instead of a 500. The test that pinned the 500 now pins the 422.

**Blocked by:** 05

**Status:** open

- [ ] API test: a 1:10 split after the sale year (adjusted closes divided by 10) leaves the baseline unchanged
- [ ] API test: a month with only an adjusted close is a missing month
- [ ] API test: non-EUR gives 422 with the contract's type and extensions
- [ ] `make codegen` is run if the OpenAPI responses change
- [ ] Doc-writer: manual baseline section states quoted closes

# 06: Box 3 on Quoted closes, 7-day window, non-EUR refused

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decisions 4, 5 and 7, for Box 3.

- The Value on 1 January uses each Symbol's last Quoted close on 1 January or in the 7 days before it, read through `quoted_close_series_batch`.
- With none in that window, the Symbol is Price missing, as today.
- A non-EUR close is refused with the 422 `currency-not-supported` problem from the plan Contracts, instead of being counted as EUR.

**Blocked by:** 05

**Status:** open

- [ ] API test: a quoted close on 31 December is used. An adjusted close that differs is ignored.
- [ ] API test: the only close is 8 days before 1 January, so Price missing. With 7 days, it is used.
- [ ] API test: a Quoted close missing while an adjusted one exists gives Price missing
- [ ] API test: a non-EUR close gives 422 with the contract's type and extensions
- [ ] `make codegen` is run if the OpenAPI responses change
- [ ] Doc-writer: manual Box 3 page states quoted close and the 7-day window; spec 07's wording is not edited (this spec supersedes it)

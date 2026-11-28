# 08: Past Portfolio value on Quoted closes

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decision 4, for Portfolio value.

- Past days of Portfolio value and performance use the last Quoted close on or before each day.
- Today still uses the Latest price, which is unchanged.
- A held Symbol with no Quoted close on or before a past day is listed as missing.

**Blocked by:** 05

**Status:** open

- [ ] API test: a distributing Symbol's past value uses the quoted price, not the lower adjusted one
- [ ] API test: today's value still uses the Latest price
- [ ] API test: a past day with only adjusted closes lists the Symbol as missing
- [ ] Reads stay batched (`query_budget()`)
- [ ] Doc-writer: manual performance and portfolio pages state quoted closes for past days

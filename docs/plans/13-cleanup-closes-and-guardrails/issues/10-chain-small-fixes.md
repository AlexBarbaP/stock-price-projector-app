# 10: Compute pool shutdown, English month names, latest plan date, two documented limits

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decisions 9 to 11.

- The compute executor's worker pool shuts down in the app lifespan on stop.
- Plan-month notifications use fixed English month names, independent of the locale.
- The plan recalculation reads the latest plan date only when the not-before-latest rule applies.

**Blocked by:** —

**Status:** open

- [ ] Lifespan test: after the app stops, the pool is shut down (submitting raises)
- [ ] A test with a non-English locale set, or with the month-name source patched, still gives English names
- [ ] A test proves the latest plan date isn't read on the path without the rule, and the existing late-catch-up behaviour is unchanged
- [ ] Doc-writer: the manual's daily-chain page states the two limits (a dead-lettered daily price event leaves yesterday's labels until the next run; a late catch-up day before a newer snapshot skips its plan), and is checked against its catch-up wording

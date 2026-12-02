# 20: M1 fix-forward — market data settings link, price axis format

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Findings:** .backlog/14/reviews/M1.md (M1-1, M1-2) in the main checkout

**What to build:**

- **M1-1.** The notification link screen `market_data_settings` (added by 14-04) opens Settings on the Market data section. Price-update-failed and Provider-limit-reached notifications show their Open link again, labelled as the design and audit 04-notifications.md say ("Open market data settings").
- **M1-2.** Price axes (Price chart, Projection chart) show prices in the price format (`lib/format.ts`, up to 4 decimals as the axis needs; ticks such as 29,5 and 30,25 stay distinct). Whole-euro labels stay only on portfolio-value axes (Performance, Baseline). Correct ADR 0057 and the task-03 chart decision wording through the doc-writer.

**Blocked by:** None

**Status:** open

- [ ] Page test: a market_data_settings notification renders an Open link to Settings, Market data section (failing first)
- [ ] Chart test: price axis ticks 29.5 and 30.25 format distinctly; portfolio-value axis keeps whole euros (failing first)
- [ ] Mutation check for both tests
- [ ] Doc-writer: ADR 0057 and docs/manual/notifications.md and chart pages corrected

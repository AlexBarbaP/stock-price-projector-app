# 01: Pure planning function `plan_withdrawals`

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** The heart of the spec: a pure function in `withdrawal.domain` that turns the year's target, withdrawals per month, holdings, per-ETF valuations and the scaling into a month-by-month plan (Grill Decisions 1–4, 6–9). No I/O, no clock, no module imports; the use case passes today's date.

**Blocked by:** —

**Status:** open

- [ ] Domain types: `PlanInputs` (today, target, sales and dividends per month, `dividends_count`, holdings with value, per-symbol score/label/high target, `LabelThresholds`, `ValuationScaling`), `Plan`, `PlanMonth` (past, current, future), `SuggestedSale` (symbol, whole shares, limit price, amount), `SkippedEtf` (symbol, reason `underpriced`/`no-valuation`/`no-limit-price`/`no-shares`), `NothingToSellReason`; all immutable, invariants in constructors
- [ ] Portfolio label from the holdings-value-weighted score through the thresholds (strictly above / below); symbols without a score or value excluded; none → `no-valuation`
- [ ] Monthly amount per Grill Decision 8: `round_money(min(R × multiplier ÷ n, R))`, current month minus `W_now`, `R` reduced by withdrawals and planned proceeds, December last, no carry-over
- [ ] ETF order by score descending (ties: holding value, then SymbolId); limit = high target rounded down to the cent; whole shares rounded down; remainder to the next ETF; later months use the holdings left after earlier months' planned shares
- [ ] Summary: withdrawn so far, target, projected year-end total; dividends count only when the flag is on
- [ ] Unit tests at seam 1 for every worked example E1–E8 in Grill Decision 9, with expected values typed in by hand
- [ ] Hypothesis properties: never more shares than held; shares whole and ≥ 0; Σ planned proceeds ≤ `R` − `W_now`; no underpriced suggestion; order follows score descending; no month after December; deterministic
- [ ] Glossary (doc-writer): Withdrawal year, Withdrawal plan, Plan month, Suggested sale, Portfolio label, Valuation scaling, Withdrawn so far, Projected year-end total, Shortfall

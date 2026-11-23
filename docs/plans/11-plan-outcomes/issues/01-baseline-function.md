# 01: Pure baseline comparison function

**Spec:** docs/specs/11-plan-outcomes.md (Grill Decisions override the body)
**Plan:** docs/plans/11-plan-outcomes/plan.md ("Contracts with other specs" is binding)

**What to build:** A pure function in `withdrawal.domain`: the year's sales (date, symbol, quantity, gross amount) and each symbol's first trading-day close per month in the comparison range give, per symbol, actual and baseline average price and proceeds and the difference, plus total proceeds (Grill Decisions 2, 9–12).

**Blocked by:** —

**Status:** open

- [ ] Comparison range: first month with a sale to December, or to the current month for the current year (today passed in)
- [ ] Baseline per symbol: `T_s ÷ M` euros a month at the month's first trading-day close; average = `T_s` ÷ baseline shares; baseline proceeds = actual shares × baseline average; a month without a close excluded for that symbol and flagged
- [ ] Gross amounts only; dividends never enter
- [ ] Unit tests at seam 1 with Grill Decision 12's examples typed in by hand (symbols A and B, totals +€420.00 / +11.11%, B's missing December close, a year with no sales)
- [ ] Hypothesis: baseline euros sold per symbol equal `T_s`; difference sign follows actual average vs baseline average; deterministic
- [ ] Glossary (doc-writer): Baseline comparison, First trading-day close

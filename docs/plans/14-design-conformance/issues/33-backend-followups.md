# Cleanup: backend follow-ups from the cleanup reviews

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during cleanup tasks 23-28 (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules. An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on.

- [ ] **L67** (from task 25, ~5 lines): Target source summary says 'your weights' for a converted equal set (33,34/33,33/33,33) because it tests exact equality of weights  
  Where: backend/src/app/valuation/domain/target_source.py _consensus_summary  
  Why: needs 14-23 landed (weights as percentages)
- [ ] **L68** (from task 26, ~1 lines): Strict xfail for the L34 race has no raises=AssertionError  
  Where: backend/tests/withdrawal/test_record_sale_api.py:319  
  Why: Review 26-r1 non-blocking
- [ ] **L69** (from task 26, ~15 lines): Owner-zone placement test greps source text; use an import-linter contract or AST check  
  Where: backend/tests/portfolio/test_owner_zone_placement.py  
  Why: Review 26-r1 non-blocking
- [ ] **L70** (from task 26, ~10 lines): L19 fallback test fake returns empty recorded_sales; assert Recorded sales come through  
  Where: backend/tests/withdrawal/test_record_sale_fallback.py  
  Why: Review 26-r1 non-blocking
- [ ] **L74** (from task 27, ~10 lines): Widen the IBKR account backstop to paper/advisor shapes (DU, F, I + 7-8 digits) so non-U accounts on misaligned rows are masked  
  Where: backend/src/app/portfolio/adapters/outbound/ibkr_flex_parser.py:259,299  
  Why: Review 27-r2 non-blocking; privacy hardening
- [ ] **L75** (from task 27, ~15 lines): IBKR row error reasons can echo an account value (swapped cells: 'Asset class U0000001 is not supported'); mask reasons too  
  Where: backend/src/app/portfolio/adapters/outbound/ibkr_flex_parser.py:359,385,389,430  
  Why: Review 27-r2 non-blocking; privacy hardening

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

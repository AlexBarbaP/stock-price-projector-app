# Cleanup: mask the IBKR account number in stored raw lines

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during the spec 14 build (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, additive backend fields, Decimal money, module boundaries, glossary). An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on; do not stretch the task.

- [ ] **L32** (from task 11, ~40 lines): Mask the IBKR ClientAccountID (broker account number) in an unreadable row's stored raw line; tests for the raw cap, NUL replacement and recorded_at kept on edit; DEGIRO Account column check test; empty file closest_format null  
  Where: backend/src/app/portfolio (imports, parsers)  
  Why: Review 11-r1 N2 to N5
- [ ] **L33** (from task 11, ~2 lines): Amend spec 05 line 122 ('raw content is never stored'): unreadable rows' raw line is now stored with the import until confirm, cancel or expiry (audit IM-42)  
  Where: docs/specs/05-broker-csv-import.md  
  Why: Review 11-r1 N1; spec contradicts the built behaviour

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

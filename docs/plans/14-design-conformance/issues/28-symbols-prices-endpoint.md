# Cleanup: symbols list prices_as_of read and the unused prices endpoint

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during the spec 14 build (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, additive backend fields, Decimal money, module boundaries, glossary). An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on; do not stretch the task.

- [ ] **L35** (from task 13, ~15 lines): GET /symbols list-level prices_as_of reads all symbols' last prices per page request; use a single max read  
  Where: backend/src/app/marketdata/application/queries/list_symbols.py  
  Why: Review 13-r2 note
- [ ] **L36** (from task 14, ~40 lines): GET /api/v1/symbols/{symbol_id}/prices is no longer called by the frontend after the D04 PriceChart was deleted; decide whether to keep or remove it  
  Where: backend/src/app/marketdata (prices endpoint), frontend/src/api/generated  
  Why: Ticket 14 deleted the only caller; removing an endpoint is outside its acceptance criteria

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

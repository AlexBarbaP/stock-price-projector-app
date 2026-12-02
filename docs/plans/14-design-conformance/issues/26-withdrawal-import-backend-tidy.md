# Cleanup: withdrawal and import backend tidy

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during the spec 14 build (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, additive backend fields, Decimal money, module boundaries, glossary). An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on; do not stretch the task.

- [ ] **L19** (from task 07, ~15 lines): POST /withdrawal/sales with plan_pending=true returns the stored plan without Recorded sales or prices_stale  
  Where: backend/src/app/withdrawal/application/record_sale.py (_stored_plan)  
  Why: The fallback path avoids every extra read so it never fails after a recorded sale; the next GET /plan has them
- [ ] **L22** (from task 07, ~15 lines): Cap carried_in at what is still to withdraw when the target or multiplier is lowered during a month  
  Where: backend/src/app/withdrawal/domain/plan.py  
  Why: Review 07-r2 N8
- [ ] **L27** (from task 00, ~25 lines): refresh_prices_as_of forward-only and timezone checks live in the use case, not the PlanSnapshot aggregate (M2-5)  
  Where: backend/src/app/withdrawal  
  Why: M2 review optional
- [ ] **L34** (from task 12, ~20 lines): Race: a TransactionRecorded handler taking the year lock first leaves the triggering sale unstored  
  Where: backend/src/app/withdrawal  
  Why: Review 12-r1 N1, rare
- [ ] **L41** (from task 00, ~20 lines): Import closest_format ranking can name IBKR for a DEGIRO-like file (M3-5)  
  Where: backend/src/app/portfolio/adapters/outbound (parsers)  
  Why: M3 review optional
- [ ] **L42** (from task 00, ~5 lines): Import command imports OWNER_ZONE from the performance query module (M3-6, 11-r1 N6)  
  Where: backend/src/app/portfolio/application  
  Why: M3 review optional

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

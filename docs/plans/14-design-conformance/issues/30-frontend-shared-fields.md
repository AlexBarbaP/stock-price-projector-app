# Cleanup: shared field pieces, DataAge duplicate, model names, transaction sheet

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during the spec 14 build (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, additive backend fields, Decimal money, module boundaries, glossary). An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on; do not stretch the task.

- [ ] **L6** (from task 02, ~40 lines): Remove the duplicate valuation/DataAge.tsx in favour of the shared DataAgeBadge (DS-27)  
  Where: frontend/src/features/valuation/DataAge.tsx  
  Why: Review 02-r1 N1; the Symbol valuation screen task (14) should do it
- [ ] **L7** (from task 02, ~30 lines): Duplicate valuation/DataAge.tsx duplicates DataAgeBadge (DS-27)  
  Where: frontend/src/features/valuation/DataAge.tsx  
  Why: Valuation screen ticket should swap it for DataAgeBadge
- [ ] **L26** (from task 00, ~60 lines): Settings field pieces hand-built (FieldError, label+Select, label+Switch, raw text-[13px]); fold into the shared FormField (M2-4)  
  Where: frontend/src/features/settings, components/ui  
  Why: M2 review optional; Wallet/Import/Record sale tickets should reuse
- [ ] **L29** (from task 00, ~20 lines): MODEL_NAME hard-codes model display names in the frontend (M2-7)  
  Where: frontend/src/features/valuation/labels.ts  
  Why: M2 review optional
- [ ] **L30** (from task 00, ~10 lines): Settings weights: show an 'Applies when you save.' hint on the share columns while a weight is edited  
  Where: frontend/src/features/settings/ValuationSection.tsx  
  Why: M2 review note on the weights deviation
- [ ] **L39** (from task 00, ~15 lines): Transaction sheet: 'You hold N shares' is today's holding while the oversell error uses the trade-date holding without naming the date (M3-2)  
  Where: frontend/src/features/wallet/TransactionFormSheet.tsx  
  Why: M3 review optional
- [ ] **L40** (from task 00, ~25 lines): Valuation custom From/To fields hand-built beside FormField and DateRangeFilter, no From-after-To guard (M3-3)  
  Where: frontend/src/features/valuation/ValuationControls.tsx  
  Why: M3 review optional

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

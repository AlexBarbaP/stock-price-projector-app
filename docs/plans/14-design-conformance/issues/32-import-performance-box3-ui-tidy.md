# Cleanup: import, performance, Box 3, wallet and labels UI follow-ups

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during the spec 14 build (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, additive backend fields, Decimal money, module boundaries, glossary). An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on; do not stretch the task.

- [ ] **L23** (from task 06, ~15 lines): Box 3: decide whether last year lacking rates in Jan to Apr gets a No rates set row (N3); today in UTC vs Amsterdam at New Year (N6); glossary wording of Date not reached (N8)  
  Where: backend/src/app/taxation, docs/GLOSSARY.md  
  Why: Review 06-r1 non-blocking
- [ ] **L24** (from task 09, ~15 lines): Box 3 rates: clear the saved-years list when a later save is refused before any request; test the Close label on an error toast  
  Where: frontend/src/features/settings/TaxationSection.tsx, components/ui/sonner.tsx  
  Why: Review 09-r2 N-r2-2, N-r2-3
- [ ] **L25** (from task 00, ~40 lines): Labels tile computes the oldest close and shared period in the browser (A11) and stops at 100 symbols (M2-3)  
  Where: frontend/src/features/valuation/LabelsTile.tsx  
  Why: M2 review optional
- [ ] **L37** (from task 15, ~15 lines): Wallet small items: Symbol select double chevron (N3), test that a zero gain on the Portfolio value tile is uncoloured (N10)  
  Where: frontend/src/features/wallet, components/ui/select.tsx  
  Why: Review 15-r1/r2 non-blocking
- [ ] **L43** (from task 16, ~50 lines): Performance: fill cuts the stepped Net invested corner on buy/sell days (N4); period start off by a day on month ends (N3); zoom slider overview line (N7); lib/monthAxis direct unit test (N9); 'Check by hand' arithmetic below the allowance (N5)  
  Where: frontend/src/features/wallet/Performance*, lib/monthAxis.ts, features/box3  
  Why: Review 16-r1 non-blocking
- [ ] **L44** (from task 16, ~20 lines): last_year as int|None instead of 0 sentinel; a press callback on SegmentedControl instead of the wrapper span  
  Where: backend/src/app/taxation/adapters/inbound/http.py, components/ui/segmented-control.tsx  
  Why: Review 16-r2 non-blocking
- [ ] **L45** (from task 17, ~25 lines): Import: test the stepper unresolved count and its fallback (N13); drop the info icon on the Upload-detected reason (N14); 'Search and add symbol' opens Symbols without the ISIN filled in  
  Where: frontend/src/features/import  
  Why: Review 17-r2 non-blocking; implementer open item
- [ ] **L57** (from task 19, ~25 lines): M4-1 Import Confirm Total can exceed the sum of product rows (rows without a product); needs an API count, not a frontend subtraction  
  Where: frontend/src/features/import/ConfirmStep.tsx:87-94 + portfolio import API  
  Why: M4 review optional
- [ ] **L59** (from task 19, ~5 lines): M4-3 Performance Difference tile colours zero green; reuse signTone from lib/tone  
  Where: frontend/src/features/performance/PerformanceSection.tsx:117-119  
  Why: M4 review optional
- [ ] **L62** (from task 19, ~3 lines): M4-6 Duplicates step reason says 'Confirm is disabled' while the button is Continue  
  Where: frontend/src/features/import/ImportPage.tsx:80  
  Why: M4 review optional
- [ ] **L63** (from task 19, ~10 lines): M4-7 Box 3 route default year and upper bound from the browser clock; use API last_year  
  Where: frontend/src/router.tsx:70,75  
  Why: M4 review optional

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

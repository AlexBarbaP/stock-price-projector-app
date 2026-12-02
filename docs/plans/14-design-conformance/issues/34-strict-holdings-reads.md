# Cleanup: strict holdings reads outside the what-if lookup

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** review .backlog/14/reviews/30-r2.md (N6, N7, N9) in the main checkout.

**What to build:** fix each item below. Keep the architecture rules (aggregate invariants, no public setters). Behaviour for valid ledgers must not change.

- [ ] **L80** (from task 30, ~10 lines): Unfiltered GetHoldings now replays leniently, so an oversold stored ledger (manual DB edit) is floored silently instead of failing loudly; use lenient replay only for a filtered GetHolding  
  Where: backend/src/app/portfolio/application/queries/holdings.py:51  
  Why: Review 30-r2 non-blocking
- [ ] **L81** (from task 30, ~15 lines): SymbolLedger.holding() calls the lenient builder via a lenient flag; use a strict replay with a shared Holding builder  
  Where: backend/src/app/portfolio/domain/ledger.py:39,192-205  
  Why: Review 30-r2 non-blocking
- [ ] **L82** (from task 30, ~3 lines): Document that a filtered what-if HoldingRow only has meaningful shares (money fields describe no real position)  
  Where: backend holdings API / docs  
  Why: Review 30-r2 non-blocking

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

# Cleanup: valuation, identity and symbols backend tidy

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during the spec 14 build (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, additive backend fields, Decimal money, module boundaries, glossary). An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on; do not stretch the task.

- [ ] **L5** (from task 04, ~10 lines): Symbols cursor: reject a lone UTF-16 surrogate in the name (encode utf-8 inside the try); test equal names across a page boundary  
  Where: backend/src/app/marketdata/application/queries/list_symbols.py  
  Why: Review 04-r2 non-blocking
- [ ] **L8** (from task 05, ~20 lines): Valuation summary: test that only weighted models count as too-few-data; pin half-even in ratio_4dp; show a custom period in the app's date format  
  Where: backend/src/app/valuation  
  Why: Review 05-r2 non-blocking
- [ ] **L12** (from task 00, ~20 lines): Valuation summary patched onto the result after resolve_target_source (M1-4)  
  Where: backend/src/app/valuation  
  Why: M1 review optional
- [ ] **L13** (from task 00, ~10 lines): Identity adapter reads PasswordPolicy.MIN_LENGTH from the domain directly (M1-5)  
  Where: backend/src/app/identity/adapters  
  Why: M1 review optional
- [ ] **L14** (from task 00, ~5 lines): Glossary rows for the notification reference and weight_shares (M1-6)  
  Where: docs/GLOSSARY.md  
  Why: M1 review optional
- [ ] **L16** (from task 00, ~15 lines): min_samples is a constant, not the applied threshold (M1-8)  
  Where: backend/src/app/valuation  
  Why: M1 review optional
- [ ] **L17** (from task 00, ~10 lines): first_trading_date hint survives a failed Backfill; ticket 13 should note it (M1-9)  
  Where: backend/src/app/marketdata  
  Why: M1 review optional
- [ ] **L28** (from task 00, ~20 lines): Period step labels built in the valuation HTTP adapter, not the application layer (M2-6)  
  Where: backend/src/app/valuation/adapters/inbound  
  Why: M2 review optional
- [ ] **L38** (from task 00, ~10 lines): Flaky timing test: test_a_request_during_a_long_precompute_is_not_delayed (0.1 s bound) failed at 0.168 s under full-suite load in the M3 gate; passes alone 3 of 3  
  Where: backend/tests/daily_chain/test_model_work_off_loop.py  
  Why: M3 gate run 1, seed 441059147; environmental, not caused by spec 14
- [ ] **L64** (from task 23, ~5 lines): Target source summary says 'your weights' for a converted equal set (33,34/33,33/33,33) because it tests exact equality of weights  
  Where: backend/src/app/valuation/domain/target_source.py _consensus_summary  
  Why: Cosmetic wording after the data conversion; out of the ticket's criteria

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green

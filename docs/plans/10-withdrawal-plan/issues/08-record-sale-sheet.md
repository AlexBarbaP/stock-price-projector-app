# 08: Record-sale sheet on the plan and e2e journey 3

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** A Record sale action per suggested sale opens spec 04's `TransactionFormSheet` locked to sell, prefilled with symbol, shares and limit price; the owner corrects price, shares, date and fees; it submits through `POST /api/v1/withdrawal/sales`, shows "Sale recorded. Plan updated." and refreshes the plan.

**Blocked by:** 05, 07

**Status:** open

- [ ] Adds an `onSubmit` override prop to `TransactionFormSheet` if it lacks one, without changing its Wallet behaviour
- [ ] Oversell problem shown in the sheet ("You hold 40 shares; you can't sell 55")
- [ ] Vitest: prefill, submit, oversell error, plan query invalidated
- [ ] Playwright e2e journey 3 (one file, serial): seeded symbol, holding, valuation and target → open the plan → record the suggested sale → the plan shows it as withdrawn and the next suggestion changes; the sell appears in the Wallet
- [ ] Manual (doc-writer): recording a sale

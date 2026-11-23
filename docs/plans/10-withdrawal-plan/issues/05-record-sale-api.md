# 05: Record sale through the portfolio

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** `POST /api/v1/withdrawal/sales` (symbol, trade date, quantity, price, fees) calls `PortfolioApi.record_sell`, then `RecalculatePlan(sale-recorded)` and returns the plan (Grill Decision 13). `withdrawal` never writes the portfolio schema.

**Blocked by:** 03

**Status:** open

- [ ] Use case `RecordSale` through an outbound port wrapping `PortfolioApi.record_sell`; portfolio's oversell error becomes a 422 problem with its message
- [ ] 201 with the plan body of `GET /plan`; the following `TransactionRecorded` delivery stores no second snapshot
- [ ] Tests at seam 2 with a fake `PortfolioApi` (oversell, validation, plan returned) and one full-stack API test with the real portfolio module: sale recorded → sell transaction listed by `GET /transactions` → plan recalculated with the sale counted as withdrawn at net proceeds
- [ ] `make codegen` diff committed

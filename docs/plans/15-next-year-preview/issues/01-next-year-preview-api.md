# 01: Next-year preview: domain function, query and `GET /withdrawal/plan/next-year`

**Spec:** docs/specs/15-next-year-preview.md (Grill Decisions override the body)
**Plan:** docs/plans/15-next-year-preview/plan.md (Contracts are binding)

**What to build:** the owner can ask the API what next year's withdrawals look like before 1 January. The response gives the year after the current Withdrawal year (Amsterdam date), the Yearly target it uses and where that came from, and twelve even monthly amounts that add up to the target exactly: January to November at `round_money(target ÷ 12)` (ADR 0004), December taking the rest. With no target for next year it uses the current year's target (`prefilled`); with neither, `no-target` and no months. It is a Next-year preview, not a Withdrawal plan: no Suggested sales, no Valuation scaling, nothing stored, no event.

**Blocked by:** None (can start immediately)

**Status:** open

- [ ] Pure domain function in `withdrawal.domain` returning a `NextYearPreview` (year, status `ok`/`prefilled`/`no-target`, target and target year, twelve months, total); no clock, no I/O, Money stays `Decimal`
- [ ] Domain unit tests: €12,000 → twelve × €1,000; €10,000 → eleven × €833.33 and December €833.37; €0 → twelve × €0 (`ok`); prefilled from the year before; neither → `no-target`, no months
- [ ] Hypothesis property: twelve months, every amount ≥ 0, sum equals the target exactly, January to November equal
- [ ] Query use case: the current year from the Clock port (`owner_today`), both targets in one `WithdrawalYearReader.get_many` call; no repository write, no Plan snapshot, no event
- [ ] `GET /api/v1/withdrawal/plan/next-year` in its own router file included by the withdrawal router, session required, euro amounts like the plan's other fields
- [ ] API tests with a fixed Clock against a real database: next-year target → `ok`; only the current year → `prefilled` with `target_year` the current year; none → `no-target`; on 1 January the preview year moves on (2027 → 2028); no Plan snapshot row and no outbox row written; the every-endpoint session check covers 401
- [ ] F36 timing: an API test asserts the endpoint answers in under 1 s (`time.perf_counter`, best of a few runs, as the projection timing tests do)
- [ ] N+1 detector stays green; no financial values logged
- [ ] `make codegen` diff (`openapi.json`, generated client) in the same commit
- [ ] Doc-writer: `docs/manual/withdrawal.md` (what the preview answers) and the `withdrawal` rows of `docs/manual/code-area-map.md`; the glossary already has "Next-year preview"

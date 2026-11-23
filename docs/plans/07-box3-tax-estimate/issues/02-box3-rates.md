# 02: Box 3 rates per year, with fiscal partner and owner's allocation

**Spec:** docs/specs/07-box3-tax-estimate.md (Grill Decisions override the body)
**Plan:** docs/plans/07-box3-tax-estimate/plan.md ("The Box 3 rule" is binding)

**What to build:** the `Box3Rates` aggregate in `taxation`, one per year. It holds the deemed return, the allowance per person (Money EUR), the rate, the fiscal partner flag and the owner's allocation. It comes with its repository and table, plus `GET /api/v1/box3/rates` and `PUT /api/v1/box3/rates/{year}` (create or replace). Nothing is seeded (Grill Decisions 1, 3 and 9).

**Blocked by:** —

**Status:** open

- [ ] Invariants in the constructor and methods, with no public setters. Deemed return, rate and allocation are `Decimal` in [0, 1]. The allowance is ≥ 0 EUR. Without a partner the allocation must be 1; setting a partner without an allocation defaults it to 0.5. The year is between 2000 and next year (Clock)
- [ ] Invalid input is refused with a 422 problem naming the field. The request is validated with a typed model at the adapter
- [ ] `GET /box3/rates` lists every year with rates, ordered by year (a bounded list, at most one row per year)
- [ ] Additive Alembic migration in the `taxation` schema. Nothing is seeded
- [ ] Unit tests of the aggregate's invariants (boundaries 0 and 1, negative allowance, allocation without a partner)
- [ ] Seam (d) repository test against a real database. Seam (e) API tests: create, replace, list, invalid values, 401 without a session
- [ ] `make codegen` run and committed
- [ ] Glossary: Box 3 rates, Deemed return, Tax-free allowance, Fiscal partner, Owner's allocation (doc-writer)

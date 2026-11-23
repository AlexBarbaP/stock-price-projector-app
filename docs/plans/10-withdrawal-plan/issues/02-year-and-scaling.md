# 02: Withdrawal year and scaling settings

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** The owner's inputs, stored and served: a `WithdrawalYear` aggregate (year, target € ≥ 0, dividends flag default yes) and a single-row `WithdrawalSettings` aggregate (scaling ×1.5 / ×0.75 / ×0, each 0–3 with ≤ 2 decimals), each changed by its own command (Grill Decisions 1, 11, 12). Adds the module's event tables from `app.platform.events` so later tasks can publish and subscribe.

**Blocked by:** —

**Status:** open

- [ ] Additive migration in the `withdrawal` schema: `withdrawal_year` (PK year), `withdrawal_settings` (single row, seeded with the defaults), plus `outbox`, `outbox_delivery`, `inbox` through the spec 02 helper
- [ ] Commands `SetYearlyTarget` and `SetValuationScaling` with repositories; invariants (target ≥ 0 EUR, multipliers in range) in the aggregates
- [ ] `GET`/`PUT /api/v1/withdrawal/years/{year}` (`target`, `dividends_count`, read-only `previous_target`; an unset year returns 200 with `target: null` and `previous_target`, not an error) and `GET`/`PUT /api/v1/withdrawal/settings`; typed request models, problem details, session required
- [ ] Tests at seam 2: API against a real database (round-trip, validation errors, defaults, previous_target); repository round-trip
- [ ] `make codegen` diff committed
- [ ] ADR (doc-writer): Withdrawal year and Withdrawal settings as two aggregates

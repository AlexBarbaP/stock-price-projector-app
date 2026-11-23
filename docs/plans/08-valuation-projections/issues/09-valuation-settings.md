# 09: ValuationSettings aggregate, settings endpoints, ValuationSettingsChanged

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Contracts with other specs" is binding)

**What to build:** The `ValuationSettings` aggregate (one per installation): target source, per-model weights, label thresholds, the four model parameter sets, the period suggestion rule, minimum data points, and a `settings_version` incremented per change. Invariants in the constructor and methods: weights ≥ 0 with at least one non-Monte-Carlo weight > 0; thresholds as `LabelThresholds`; rule as `PeriodSuggestionRule`; paths 1,000…100,000; k > 0; lengths ≥ 2; minimum points ≥ the hard floors. Additive migration in the `valuation` schema for the settings table and `valuation`'s outbox and inbox (spec 02's template). Repository; command `UpdateValuationSettings` that saves and publishes `ValuationSettingsChanged(settings_version, changed)` through `EventPublisher` in the same transaction. `ProjectSymbol` and `SuggestPeriod` read the repository. `GET` and `PUT /api/v1/valuation/settings` (full document; 422 problem on invalid input). The event type is exported from `app.valuation.application.api`. `make codegen`.

**Blocked by:** 04

**Status:** open

- [ ] Domain tests: each invariant rejects its bad case; an update changing only the thresholds reports `changed = ("thresholds",)`
- [ ] Integration (real database): the first read returns the defaults; update then read round-trips; the outbox row is written in the same transaction and rolls back with it
- [ ] API: GET / PUT round-trip; PUT with every weight 0 except Monte Carlo → 422; thresholds −10 / +5 accepted, +5 / −10 rejected; 401 without a session
- [ ] `ProjectSymbol` uses the stored k (k = 2 gives ticket 02's 81.8731 / 122.1403 band through the use case) and the stored weights
- [ ] The migration is additive; the migration test passes
- [ ] `docs/context-map.md`: `ValuationSettingsChanged` → withdrawal (10), valuation precompute (12), valuation label board (08)

# 10: Projection cache keyed on symbol, model, period, window, parameters, last price date

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md

**What to build:** A `projection_cache` table in the `valuation` schema (additive migration): unique key (symbol, model, period, window, parameters hash, last price date, result version), JSONB payload. A repository implementing `ProjectionCache`. `ProjectSymbol` reads the four model results in one query and writes the misses in one statement; consensus and target source stay per request (Grill Decision 16). Parameters hash = SHA-256 of the model's parameters as canonical JSON (domain helper). The result version is a module constant spec 09 bumps.

**Blocked by:** 09

**Status:** open

- [ ] Seam 2: a second call with the same inputs runs no model (a counting fake model function in the registry under test)
- [ ] A new last price date or a changed model parameter misses; a changed weight or threshold still hits
- [ ] Integration: put / get round-trip; a result-version mismatch misses
- [ ] API: two identical projection requests under the N+1 detector; the second reads the cache once and runs no model
- [ ] ADR "Projection cache key and payload" (JSONB, result version, no eviction) added to the index

# 03: Shared kernel and rounding policy

**Spec:** docs/specs/00a-walking-skeleton.md (Grill Decisions 1, 2)

**What to build:** The shared kernel value objects every module will use, so money is exact and invalid identifiers can't be built.

**Blocked by:** 01 (built after 02 in the supervised sequence)

**Status:** done

- [x] Money (Decimal amount + Currency), Currency (ISO 4217), ISIN (format + check digit), SymbolId, DateRange (start ≤ end), Clock port — immutable, validating on construction; no binary floats in money types
- [x] Money addition/comparison exact; mixed currencies refused
- [x] Rounding helpers: money 2 dp, prices 4 dp, quantities up to 6 dp, ROUND_HALF_EVEN at the boundary
- [x] ID generator as an application-level port (not shared kernel) producing UUIDv7
- [x] Unit + Hypothesis property tests with independently derived expected values (e.g. real ISINs)
- [x] ADRs: shared kernel contents; rounding policy

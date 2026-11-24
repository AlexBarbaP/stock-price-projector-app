# 0004. Rounding policy

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Financial figures must be exact where they are stored, summed or compared (PRD A10), while the valuation models use floating-point maths internally. We need one rule for the scale, rounding mode and the place where floats become decimals. Spec 00a, Grill Decision 1.

## Decision

- Money amounts: 2 decimal places. Prices: 4 dp. Share quantities: quantized to 6 dp (up to 6 meaningful). FX rates are Decimal and are not rounded by this policy until a use case needs a stored scale.
- Mode: `ROUND_HALF_EVEN` (banker's rounding) for all of them, applied only at the boundary when a value is stored or shown, never between intermediate steps. Whole-share limits are enforced by the withdrawal plan, not by the type.
- Model floats convert to Decimal once, at the use-case boundary, through `rounding.from_model_float`, which uses `Decimal(repr(x))` (the shortest round-trip representation) instead of `Decimal(x)`, so 2.675 becomes 2.675 rather than its binary expansion 2.67499999.... It accepts only finite floats. Any rounding then uses `round_money`, `round_price` or `round_quantity` in `app.shared_kernel.rounding`.

Worked examples (half-even): 2.675 to 2.68; 2.665 to 2.66; 0.125 to 0.12; 0.135 to 0.14.

## Consequences

- Rounding bias averages out across many rows, and every boundary rounds identically.
- Intermediate Decimal results keep full precision until stored or shown; sums of stored values may differ from the rounded sum of unrounded values, which is accepted.
- No float type appears in Money or in persisted columns; a float reaching Money raises `TypeError`.
- Tests assert the policy on hand-computed examples, not by re-running quantize.

## Update (2026-11-24, task 04-14)

Percentages are rounded to 2 dp (`PERCENT_DP`) with `round_percent` in `app.shared_kernel.rounding`, `ROUND_HALF_EVEN` like the rest and applied only at the boundary.

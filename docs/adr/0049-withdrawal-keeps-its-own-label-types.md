# 0049. Withdrawal keeps its own label types; weighted score rounded half-even

- **Status:** accepted
- **Date:** 2026-11-26

## Context

Spec 10 (Grill Decisions 1, 2 and 8) needs the Portfolio label from the Label thresholds, and valuation owns `ValuationLabel` and `LabelThresholds`. A domain may not import another module (only `application.api` is importable across modules, and not from the domain; ADR 0001). The holdings-value-weighted score is fractional while the thresholds are whole numbers.

## Decision

`withdrawal.domain.portfolio_label` defines its own `ValuationLabel`, `LabelThresholds` and `ValuationScaling`. The use case (ticket 03) maps valuation's published types onto them by value (label names, lower and upper threshold). The weighted score is rounded half-even to a whole score, then classified strictly above or below the thresholds, as valuation does for a Symbol's score (ADR 0044). For example 33.5 gives 34 (overpriced) and 32.5 gives 32 (on price).

## Consequences

The domain stays pure and the import-linter contracts hold. The label vocabulary exists twice; a change to valuation's labels needs a matching change in the mapping, which a use-case test should cover. Rounding before classifying keeps a Portfolio label consistent with the Symbol labels shown elsewhere.

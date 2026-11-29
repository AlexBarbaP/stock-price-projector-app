# 0058. Consensus weights are percentages that total 100

- **Status:** accepted
- **Date:** 2026-11-29

## Context

Spec 14 task 23. [ADR 0046](0046-valuation-settings-document-and-no-op-update.md) stored the Consensus weights as relative numbers from 0 to 1000. The settings screen showed shares next to them, so the owner read a weight of 40 as "40%" but nothing made the four add up. The owner chose, on 2026-11-29 (option 2), to make the weights percentages that must total 100.

## Decision

- **Percent, Decimal, 2 dp.** Each weight is a percentage between 0 and 100 with at most 2 decimals, typed as `Decimal` (the API sends and returns Decimal strings such as `25.00`; a float is refused in the domain). The four weights must total exactly 100.
- **Stored as entered.** The document keeps the percentages as sent. Nothing is rescaled on save.
- **The aggregate enforces the total.** `ValuationSettings` holds the invariant. A save that does not total 100 is a 422 problem naming the total, at `body.weights`. The response gains `weight_total`. `ModelWeights` alone stays usable for relative-share maths and tests; a model not named weighs the default share (25).
- **The Consensus divides by the weights' total**, not by 100. For a saved set (total 100) the result is identical, and models with no value or the score without Monte Carlo are still re-normalised as before. The maths is unchanged.
- **Defaults total 100.** `default_weights` in the domain gives an equal 2 dp split (25 each for four models) with the rounding remainder on the first model, so any number of models totals exactly 100.
- **Data migration 0006** (valuation schema) converts the stored row once: each weight is `w / sum x 100`, rounded half-even to 2 dp, the remainder added to the largest weight (first in model order on a tie) so the set totals exactly 100.00. Tiny-weight guard: when every non-Monte-Carlo weight would round to 0.00, the largest one that was above 0 keeps 0.01, taken from the largest weight, so the settings invariant (one non-Monte-Carlo weight above 0) still holds. The settings version stays. The downgrade keeps the percentages and writes them back as JSON numbers, because the previous code reads each weight as a number and rejects strings; 0 to 100 is inside its 0 to 1000 range.
- **UI.** The settings form validates only: a Total row, Save disabled and "Weights must total 100%" shown while the typed total is not 100. Weights go to the API as the typed decimal text.

## Consequences

The weights read as the shares they produce, and a bad set is caught at the form and at the API. Relative shares and the Consensus are unchanged on upgrade, within the 2 dp rounding. A weight so small that it rounds to 0.00 next to another surviving non-Monte-Carlo weight is dropped to 0 by the migration (accepted; valid document, unlikely for real data). API clients that send weights above 100 or a set not totalling 100 now get a 422. Supersedes ADR 0046 on the weight range only; its other decisions stand.

## Update 2026-11-29 (task 14-33)

The Target source summary says "equal weights" when the non-zero weights differ by at most 0.01, so a rounded equal split such as 33,34/33,33/33,33 reads as equal. Any larger difference still reads as "your weights".

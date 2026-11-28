# SellWindowInput

Number + unit (weeks / months / years) for the **sell window**, counted from today. Built from shadcn `Input` and a three-option SegmentedControl in one labelled group.

Shows the resulting end date from the API next to it ("ends 22 feb 2027"), which is also the date targets apply to. Changing it re-requests the valuation and the suggested analysis period; the screen updates without reload (skeletons on summary, chart and table only).

Validation (server-side, shown inline): whole number ≥ 1; the API problem detail gives the maximum.

Consumer provides: `value`, `unit`, `endDate` (from the API), onChange.

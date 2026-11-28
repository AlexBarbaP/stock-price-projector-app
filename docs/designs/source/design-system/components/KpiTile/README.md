# KpiTile

A Dashboard card with one headline figure, its label and one or two supporting lines. shadcn `Card` with `kpi` type style.

Anatomy: label (`muted-foreground`, 13px) with an optional right slot (DataAgeBadge, year); value in `kpi` (28/36, semibold, tabular); sub line with signed change (`gain`/`loss` plus the sign in text) or context; optional ProgressBar or a primary action.

Rules: one figure per tile; full precision (`€ 182.410,37`); never colour a value without a sign. Tiles sit in the Dashboard 12-column grid (see AppShell). Loading = Skeleton in the same shape; empty = a short line and a link ("Set your yearly target").

Consumer provides: label, value (preformatted string from the API value), optional delta, optional slot content.

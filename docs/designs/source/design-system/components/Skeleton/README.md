# Skeleton

shadcn `Skeleton`: grey blocks shaped like the content that is loading (PRD F36: no spinners over blank pages).

Rules:
- Keep the real layout: the card, its title and the page header render at once; only the parts waiting for data become skeletons.
- On recalculation (changing sell window or analysis period on the Symbol screen) only the affected parts turn to skeletons (summary strip, chart, comparison table); controls stay usable.
- Match line heights of the real text (KPI value 30px, rows 16px). Pulse is disabled under `prefers-reduced-motion`.
- Set `aria-busy="true"` on the loading region.

Tokens: `skeleton` fill pulsing to `muted`, `radius-sm`.

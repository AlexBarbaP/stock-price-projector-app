# AdviceNotice

The standard notice (PRD F35) on every screen or panel that shows targets, scores or plans: "Estimates based on historical prices, not investment advice."

Variants:
- **Block** (`muted` fill, info icon, `caption`-size text): at the bottom of a page or panel (Symbol screen, Withdrawal plan, each plan-outcome panel).
- **Inline** (no fill): in a card header or footer where space is tight (Dashboard "This month's plan" tile).

Rules: the exact sentence above, never shortened or dismissible; quiet styling (it must be visible, not noisy); `role="note"`. One per panel, not per row.

Consumer provides: nothing but the placement; the text is fixed in the component.
